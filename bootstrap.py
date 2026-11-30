#!/usr/bin/env python3
"""Bootstrap an Advent of Code 2026 day.

Usage:
    ./bootstrap.py <day> [--year 2026] [--force] [--no-download]

Creates `day<NN>/part{1,2}.chatter` stub files and (if a session cookie is
available) downloads the puzzle input into `day<NN>/input.txt`, plus a
best-effort example input and answer for each visible part.

Part 2 is hidden until part 1 is solved, so re-run the same command after
submitting part 1 to pick up its example. Existing files are kept (and not
re-requested) unless --force is given.

The session cookie is read from:
  1. The `AOC_SESSION` environment variable, or
  2. A `.aoc-session` file in the repo root (gitignored), or
  3. `~/.aoc-session`
"""

from __future__ import annotations

import argparse
import html
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
BASE_URL = "https://adventofcode.com"
PARTS = (1, 2)


def load_session_cookie() -> str | None:
    env = os.environ.get("AOC_SESSION", "").strip()
    if env:
        return env
    for candidate in (REPO_ROOT / ".aoc-session", Path.home() / ".aoc-session"):
        if candidate.is_file():
            value = candidate.read_text(encoding="utf-8").strip()
            if value:
                return value
    return None


def http_get(url: str, cookie: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "Cookie": f"session={cookie}",
            "User-Agent": "aoc-bootstrap (manual, one request per file)",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


_ARTICLE_RE = re.compile(
    r'<article\s+class="day-desc"[^>]*>(.*?)</article>', re.DOTALL | re.IGNORECASE,
)
_PRE_RE = re.compile(
    r"<pre[^>]*>\s*<code[^>]*>(.*?)</code>\s*</pre>", re.DOTALL | re.IGNORECASE,
)
_ANSWER_RE = re.compile(
    r"<code[^>]*>\s*<em[^>]*>([^<]+)</em>\s*</code>"
    r"|<em[^>]*>\s*<code[^>]*>([^<]+)</code>\s*</em>",
    re.IGNORECASE,
)
_BACKREF_RE = re.compile(r"\b(?:above|previous|same|this|earlier)\s+example", re.IGNORECASE)


def _text(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragment))


def extract_example(article: str) -> tuple[str | None, bool]:
    """Return (example_input, introduced_as_new_example).

    Prefers the first <pre> whose preceding paragraph mentions a new example;
    otherwise falls back to the first <pre> in the article.
    """
    first: str | None = None
    for m in _PRE_RE.finditer(article):
        body = _text(m.group(1)).strip("\n") + "\n"
        if first is None:
            first = body
        before = article[:m.start()]
        intro = _text(before[max(before.rfind("<p>"), 0):])
        if "example" in intro.lower() and not _BACKREF_RE.search(intro):
            return body, True
    return first, False


def extract_example_answer(article: str) -> str | None:
    """The last highlighted <code><em>X</em></code> outside <pre> blocks."""
    matches = _ANSWER_RE.findall(_PRE_RE.sub("", article))
    if not matches:
        return None
    return html.unescape(matches[-1][0] or matches[-1][1]).strip()


def extract_examples(page: str) -> dict[int, tuple[str, str | None]]:
    """Map part → (example input, example answer) for each visible part.

    Part 2 usually reuses part 1's example, so it only gets its own input when
    its text introduces a new one.
    """
    results: dict[int, tuple[str, str | None]] = {}
    part1_example: str | None = None
    for part, article in zip(PARTS, _ARTICLE_RE.findall(page)):
        example, is_new = extract_example(article)
        if part == 1:
            part1_example = example
        elif part1_example is not None and not is_new:
            example = part1_example
        if example is not None:
            results[part] = (example, extract_example_answer(article))
    return results


CHATTER_STUB = """# Day {n} — Part {part}
#
# Run with:
#     ./run.py {n} {part} --example     # against part{part}.example.txt
#     ./run.py {n} {part}               # against input.txt
#
# Print the final answer using:
#     say "ANSWER:", value
# Anything else printed via `say` is ignored by run.py (treated as debug).

use get_input from "../util/io"
constant input is the result of get_input

# TODO: solve day {n} part {part}
say "ANSWER:", "TODO"
"""


def write_file(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    print(f"  fetched {path.relative_to(REPO_ROOT)} ({len(text)} bytes)")


def scaffold(day: int, force: bool) -> Path:
    ddir = REPO_ROOT / f"day{day:02d}"
    ddir.mkdir(parents=True, exist_ok=True)
    for p in PARTS:
        path = ddir / f"part{p}.chatter"
        if path.exists() and not force:
            print(f"  keep    {path.relative_to(REPO_ROOT)}")
            continue
        path.write_text(CHATTER_STUB.format(n=day, part=p), encoding="utf-8")
        print(f"  wrote   {path.relative_to(REPO_ROOT)}")
    return ddir


def download(ddir: Path, year: int, day: int, cookie: str, force: bool) -> None:
    url = f"{BASE_URL}/{year}/day/{day}"

    input_path = ddir / "input.txt"
    if input_path.exists() and not force:
        print(f"  keep    {input_path.relative_to(REPO_ROOT)}")
    else:
        write_file(input_path, http_get(f"{url}/input", cookie))

    targets = {
        p: (ddir / f"part{p}.example.txt", ddir / f"part{p}.example.expected")
        for p in PARTS
    }
    if not force and all(f.exists() for pair in targets.values() for f in pair):
        print("  keep    examples")
        return

    examples = extract_examples(http_get(url, cookie))
    for p, (ex_path, exp_path) in targets.items():
        if p not in examples:
            why = ("not visible yet — re-run after solving part 1" if p == 2
                   else "no example found")
            print(f"  skip    part{p}.example.* ({why})")
            continue
        example, answer = examples[p]
        for path, text in ((ex_path, example), (exp_path, answer)):
            if path.exists() and not force:
                print(f"  keep    {path.relative_to(REPO_ROOT)}")
            elif text is None:
                print(f"  skip    {path.relative_to(REPO_ROOT)} (no answer found)")
            else:
                write_file(path, text.rstrip("\n") + "\n")
    print("  note    examples are parsed heuristically; check them against the puzzle page")


def main() -> int:
    ap = argparse.ArgumentParser(description="Bootstrap an Advent of Code 2026 day.")
    ap.add_argument("day", type=int, help="Day number (1-25)")
    ap.add_argument("--year", type=int, default=2026, help="Event year (default: 2026)")
    ap.add_argument("--force", action="store_true",
                    help="Overwrite existing stubs/inputs")
    ap.add_argument("--no-download", action="store_true",
                    help="Only scaffold; skip input download")
    args = ap.parse_args()

    if not (1 <= args.day <= 25):
        ap.error("day must be between 1 and 25")

    print(f"Bootstrapping day {args.day:02d}…")
    ddir = scaffold(args.day, args.force)

    if args.no_download:
        return 0

    # Puzzles unlock at midnight EST (UTC-5).
    unlock = datetime(args.year, 12, args.day, 5, tzinfo=timezone.utc)
    if datetime.now(timezone.utc) < unlock:
        print(f"  warn    day {args.day} unlocks at {unlock.astimezone():%Y-%m-%d %H:%M %Z} "
              f"— skipping download.")
        return 0

    cookie = load_session_cookie()
    if not cookie:
        print(
            "  warn    no session cookie found — skipping input download.\n"
            "          Set AOC_SESSION or write the cookie to .aoc-session "
            "(see README)."
        )
        return 0

    try:
        download(ddir, args.year, args.day, cookie, args.force)
    except urllib.error.HTTPError as e:
        print(f"  error   HTTP {e.code} {e.reason} for {e.url}", file=sys.stderr)
        if e.code in (400, 500):
            print("          The session cookie is probably invalid or expired.",
                  file=sys.stderr)
        return 1
    except urllib.error.URLError as e:
        print(f"  error   {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
