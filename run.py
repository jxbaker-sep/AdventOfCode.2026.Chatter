#!/usr/bin/env python3
"""Run an Advent of Code / Chatter day part and verify its output.

Usage:
    ./run.py <day> <part> [--example] [--expected <file>] [--no-verify] [--no-warn]
    ./run.py [<day> [<part>]] --all [--force-slow] [--no-warn]

    ./run.py 1 1                  # runs day01/part1.chatter on input.txt,
                                  # verifies against day01/part1.expected
    ./run.py 1 1 --example        # runs against part1.example.txt,
                                  # verifies against part1.example.expected
    ./run.py 1 1 --no-verify      # just run; print everything; don't check
    ./run.py 1 1 --no-warn        # silence Chatter's compiler warnings

    ./run.py --all                # regression: every day
    ./run.py 1 --all              # regression: every part of day 1
    ./run.py 1 2 --all            # regression: day 1 part 2, examples + real

Regressions run every input that has an expected file, and skip parts with a
.slow marker unless --force-slow is given. Debug output is shown only for
failures. The exit code is 1 if anything failed.

Solution contract:
    The .chatter script must print the final answer on a line of the form

        ANSWER: <value>

    Any other output is treated as debug (printed to stderr-stream for the
    user but ignored for verification). The script reads its input file from
    argv[0] via `use args from "std:cli"`.

Both parts share one real input. Expected files live next to it:
    day01/input.txt           → day01/part1.expected, day01/part2.expected
    day01/part1.example.txt   → day01/part1.example.expected
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
CHATTER_REPO = Path(os.environ.get("CHATTER_HOME", "/Users/jxbaker/dev/chatter-lang"))

ANSWER_RE = re.compile(r"^ANSWER:\s*(.*?)\s*$")


def chatter_command(
    script: Path, input_path: Path, no_warn: bool = False
) -> tuple[list[str], Path | None]:
    """Build the command + cwd for invoking the Chatter interpreter.

    Chatter options (like --no-warn) must come before the script path;
    anything after it is passed to the script.
    """
    opts = ["--no-warn"] if no_warn else []
    override = os.environ.get("CHATTER_CMD")
    if override:
        return override.split() + opts + [str(script), str(input_path)], None

    # Use the local ts-node from the chatter checkout. Running with cwd set to
    # CHATTER_REPO makes node resolve ts-node from its node_modules without a
    # global lookup (which can hang on a registry round-trip).
    ts_node = CHATTER_REPO / "node_modules" / ".bin" / "ts-node"
    src_cli = CHATTER_REPO / "src" / "index.ts"
    if ts_node.is_file() and src_cli.is_file():
        return [str(ts_node), str(src_cli), *opts, str(script), str(input_path)], CHATTER_REPO

    dist_cli = CHATTER_REPO / "dist" / "index.js"
    if dist_cli.is_file():
        return ["node", str(dist_cli), *opts, str(script), str(input_path)], None

    raise FileNotFoundError(
        f"Could not find a Chatter entrypoint. Tried {ts_node} and {dist_cli}. "
        f"Set CHATTER_HOME or CHATTER_CMD to override."
    )


def extract_answer(stdout: str) -> tuple[str | None, list[str]]:
    """Return (answer, debug_lines). If no ANSWER: line, answer is None."""
    answer: str | None = None
    debug: list[str] = []
    for line in stdout.splitlines():
        m = ANSWER_RE.match(line)
        if m and answer is None:
            answer = m.group(1)
        else:
            debug.append(line)
    return answer, debug


def normalize(s: str) -> str:
    return s.strip()


def copy_to_clipboard(text: str) -> str | None:
    """Best-effort copy to system clipboard. Returns tool name on success."""
    candidates: list[tuple[str, list[str]]] = []
    if sys.platform == "darwin":
        candidates.append(("pbcopy", ["pbcopy"]))
    elif sys.platform.startswith("linux"):
        candidates.append(("wl-copy", ["wl-copy"]))
        candidates.append(("xclip", ["xclip", "-selection", "clipboard"]))
        candidates.append(("xsel", ["xsel", "--clipboard", "--input"]))
    elif sys.platform.startswith("win"):
        candidates.append(("clip", ["clip"]))
    for name, cmd in candidates:
        try:
            subprocess.run(cmd, input=text.encode("utf-8"), check=True)
            return name
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    return None


def regression_cases(
    ddir: Path, part_num: str
) -> list[tuple[str, Path, Path]]:
    """Return (label, input, expected) for a part: examples, then real.

    A case is included if either file exists; the caller decides what to do
    about a missing half.
    """
    example_re = re.compile(
        rf"part{part_num}\.example(?:\.(\d+))?\.(?:txt|expected)"
    )
    indices: set[int] = set()
    for p in ddir.iterdir():
        m = example_re.fullmatch(p.name)
        if m:
            indices.add(int(m.group(1) or 0))   # 0 = unnumbered example

    cases = []
    for i in sorted(indices):
        stem = f"part{part_num}.example" + (f".{i}" if i else "")
        label = "example" + (f" {i}" if i else "")
        cases.append((label, ddir / f"{stem}.txt", ddir / f"{stem}.expected"))
    real_input = ddir / "input.txt"
    real_expected = ddir / f"part{part_num}.expected"
    if real_input.is_file() or real_expected.is_file():
        cases.append(("real", real_input, real_expected))
    return cases


def run_case(
    script: Path, input_path: Path, expected_path: Path, no_warn: bool = False
) -> tuple[str | None, list[str]]:
    """Run one regression case. Returns (failure reason or None, output)."""
    cmd, cwd = chatter_command(script, input_path, no_warn)
    proc = subprocess.run(
        cmd, cwd=cwd, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    answer, output = extract_answer(proc.stdout)
    output += proc.stderr.splitlines()
    if proc.returncode != 0:
        return f"chatter exited with code {proc.returncode}", output
    if answer is None:
        return "no `ANSWER: …` line found in stdout", output
    expected = normalize(expected_path.read_text(encoding="utf-8"))
    actual = normalize(answer)
    if actual != expected:
        return f"expected {expected!r}, got {actual!r}", output
    return None, output


def run_regression(
    day: int | None, part: str | None, force_slow: bool, no_warn: bool = False
) -> int:
    """Run all cases of a part, a day, or every day."""
    if day is None:
        ddirs = sorted(p for p in REPO_ROOT.glob("day[0-9][0-9]") if p.is_dir())
    else:
        ddirs = [REPO_ROOT / f"day{day:02d}"]

    script_re = re.compile(r"part(([12])[a-z]?)\.chatter")
    scripts: list[tuple[Path, str, str]] = []   # (script, part id, part number)
    for ddir in ddirs:
        for script in sorted(ddir.glob("part*.chatter")):
            m = script_re.fullmatch(script.name)
            if m and part in (None, m.group(1)):
                scripts.append((script, m.group(1), m.group(2)))
    if not scripts:
        print("error: no matching solutions found", file=sys.stderr)
        return 2

    passed = skipped = 0
    failures: list[str] = []
    started = time.monotonic()

    for script, part_id, part_num in scripts:
        ddir = script.parent
        name = f"{ddir.name}/part{part_id}"
        slow_marker = ddir / f"part{part_id}.slow"
        if slow_marker.is_file() and not force_slow:
            note = slow_marker.read_text(encoding="utf-8").strip()
            print(f"⏭  {name}: marked SLOW" + (f" ({note})" if note else ""))
            skipped += 1
            continue

        cases = regression_cases(ddir, part_num)
        if not cases:
            print(f"⏭  {name}: no inputs")
            skipped += 1
        for label, input_path, expected_path in cases:
            case = f"{name} {label}"
            if not expected_path.is_file():
                print(f"⏭  {case}: no {expected_path.name}")
                skipped += 1
                continue

            case_started = time.monotonic()
            if input_path.is_file():
                # Say what's running, for cases that take a while.
                if sys.stdout.isatty():
                    print(f"…  {case}", end="", flush=True)
                reason, output = run_case(script, input_path, expected_path, no_warn)
                if sys.stdout.isatty():
                    print("\r\033[K", end="")
            else:
                reason, output = f"missing {input_path.name}", []
            elapsed = time.monotonic() - case_started

            if reason is None:
                passed += 1
                print(f"✓  {case} ({elapsed:.1f}s)", flush=True)
            else:
                failures.append(case)
                print(f"✗  {case} ({elapsed:.1f}s): {reason}")
                for line in output:
                    print(f"     {line}")
                sys.stdout.flush()

    elapsed = time.monotonic() - started
    print(f"\n{passed} passed, {len(failures)} failed, {skipped} skipped "
          f"({elapsed:.1f}s)")
    for case in failures:
        print(f"  ✗ {case}")
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Run and verify a day part.")
    ap.add_argument("day", type=int, nargs="?", help="Day number (1-25)")
    ap.add_argument("part", type=str, nargs="?",
                    help="Part: 1 or 2 — optionally followed by a single "
                         "lowercase letter (e.g. '2a') to select an "
                         "alternate-implementation script that reuses part 2's "
                         "example and expected files.")
    ap.add_argument("--all", action="store_true",
                    help="Regression: run the examples and real input of the "
                         "given part, of all parts of the given day, or (with "
                         "no day) of every day.")
    ap.add_argument("--example", nargs="?", const=0, default=None, type=int,
                    metavar="N",
                    help="Use the example input. Bare --example uses "
                         "part<N>.example.txt; --example 1, --example 2, etc. "
                         "use part<N>.example.<i>.txt for days with multiple "
                         "worked examples.")
    ap.add_argument("--expected", default=None,
                    help="Override path to the expected-output file.")
    ap.add_argument("--no-verify", action="store_true",
                    help="Run but don't verify against an expected file.")
    ap.add_argument("--save", action="store_true",
                    help="Write the answer to the expected file. "
                         "Errors if the expected file already exists; use "
                         "this only to record a freshly-confirmed answer.")
    ap.add_argument("--no-warn", action="store_true",
                    help="Pass --no-warn to Chatter to silence its compiler "
                         "warnings. Errors are still shown.")
    ap.add_argument("--force-slow", action="store_true",
                    help="Run even if a part<N>.slow marker exists next to "
                         "the solution. By default such parts are skipped.")
    # Intermixed, so that options may appear between <day> and <part>.
    args = ap.parse_intermixed_args()

    if args.all:
        if (args.example is not None or args.expected or args.no_verify
                or args.save):
            ap.error("--all can't be combined with --example, --expected, "
                     "--no-verify, or --save")
        if args.part and not re.fullmatch(r"[12][a-z]?", args.part):
            ap.error(f"invalid part {args.part!r}")
        return run_regression(args.day, args.part, args.force_slow, args.no_warn)
    if args.day is None or args.part is None:
        ap.error("<day> and <part> are required unless --all is given")

    part_match = re.fullmatch(r"([12])([a-z]?)", args.part)
    if not part_match:
        print(f"error: invalid part {args.part!r}; expected 1, 2, or a "
              f"digit followed by one lowercase letter (e.g. 2a)",
              file=sys.stderr)
        return 2
    part_num = int(part_match.group(1))     # used for example/expected paths
    part_id = args.part                     # used for script and .slow marker

    ddir = REPO_ROOT / f"day{args.day:02d}"
    script = ddir / f"part{part_id}.chatter"
    slow_marker = ddir / f"part{part_id}.slow"
    if slow_marker.is_file() and not args.force_slow:
        note = slow_marker.read_text(encoding="utf-8").strip()
        print(f"⏭  skipping day{args.day:02d}/part{part_id}: marked SLOW",
              file=sys.stderr)
        if note:
            print(f"   ({note})", file=sys.stderr)
        print(f"   pass --force-slow to run anyway.", file=sys.stderr)
        return 0
    if args.example is not None:
        if args.example == 0:
            numbered = sorted(ddir.glob(f"part{part_num}.example.[0-9]*.txt"))
            numbered_re = re.compile(
                rf"^part{part_num}\.example\.(\d+)\.txt$"
            )
            numbered = [p for p in numbered if numbered_re.match(p.name)]
            if numbered:
                indices = sorted(
                    int(numbered_re.match(p.name).group(1)) for p in numbered
                )
                idx_list = ", ".join(f"--example {i}" for i in indices)
                print(
                    f"day{args.day:02d}/part{part_num} has "
                    f"{len(indices)} worked examples; re-run with one of: "
                    f"{idx_list}",
                    file=sys.stderr,
                )
                return 2
            input_path = ddir / f"part{part_num}.example.txt"
            expected_path = ddir / f"part{part_num}.example.expected"
        else:
            input_path = ddir / f"part{part_num}.example.{args.example}.txt"
            expected_path = ddir / f"part{part_num}.example.{args.example}.expected"
    else:
        input_path = ddir / "input.txt"
        expected_path = ddir / f"part{part_num}.expected"
    if args.expected:
        expected_path = Path(args.expected)

    for required in (script, input_path):
        if not required.is_file():
            print(f"error: missing {required}", file=sys.stderr)
            return 2

    cmd, cwd = chatter_command(script, input_path, args.no_warn)
    print(f"$ {' '.join(cmd)}", file=sys.stderr)

    # Stream stdout line-by-line so debug lines surface immediately on
    # long-running solutions. Stderr is forwarded in a background thread.
    proc = subprocess.Popen(
        cmd, cwd=cwd,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, bufsize=1,
    )

    def _pump_stderr() -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            sys.stderr.write(line)
            sys.stderr.flush()

    stderr_thread = threading.Thread(target=_pump_stderr, daemon=True)
    stderr_thread.start()

    answer: str | None = None
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip("\n")
        m = ANSWER_RE.match(line)
        if m and answer is None:
            answer = m.group(1)
        else:
            print(f"{line}")
            sys.stderr.flush()
    returncode = proc.wait()
    stderr_thread.join()

    if returncode != 0:
        print(f"\n✗ chatter exited with code {returncode}", file=sys.stderr)
        return returncode

    if answer is None:
        print("\n✗ no `ANSWER: …` line found in stdout", file=sys.stderr)
        return 1

    print(f"\nANSWER: {answer}")

    if args.save:
        if expected_path.exists():
            print(f"✗ refusing to overwrite existing {expected_path.relative_to(REPO_ROOT) if expected_path.is_relative_to(REPO_ROOT) else expected_path}",
                  file=sys.stderr)
            return 1
        expected_path.write_text(answer.rstrip("\n") + "\n", encoding="utf-8")
        print(f"✓ saved → {expected_path.relative_to(REPO_ROOT) if expected_path.is_relative_to(REPO_ROOT) else expected_path}")
        return 0

    if args.no_verify:
        return 0

    if not expected_path.is_file():
        print(f"\n? no expected file at {expected_path.relative_to(REPO_ROOT) if expected_path.is_relative_to(REPO_ROOT) else expected_path}")
        tool = copy_to_clipboard(answer)
        if tool:
            print(f"  📋 answer copied to clipboard via {tool} — paste into adventofcode.com")
        else:
            print(f"  (clipboard tool not found; answer above)")
        print(f"  to record this answer:")
        print(f"    echo '{answer}' > {expected_path}")
        return 0

    expected = normalize(expected_path.read_text(encoding="utf-8"))
    actual = normalize(answer)
    if expected == actual:
        print(f"✓ matches {expected_path.name}")
        return 0
    print(f"✗ expected {expected!r}, got {actual!r}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
