# Copilot Instructions

> **Hands off `.chatter` files.** The author is writing every line of Chatter
> by hand. Do not generate, complete, edit, or suggest Chatter source code.
> Limit AI assistance to `bootstrap.py`, `run.py`, README/docs, shell tasks,
> and project configuration.

Solutions to **Advent of Code 2026** puzzles, written by hand in
[Chatter](https://github.com/jxbaker/chatter) (a HyperTalk-inspired language
under active development at `/Users/jxbaker/dev/chatter-lang`).

## Bootstrapping a day

```bash
./bootstrap.py <N>            # scaffold day<NN>/ and download the input
./bootstrap.py <N> --force    # overwrite existing files, INCLUDING solutions
./bootstrap.py <N> --no-download
```

`bootstrap.py` is a stdlib-only Python script. Part 2 is hidden until part 1
is solved, so re-run it (without `--force`) afterwards to fetch part 2's
example. Never run `--force` unless the user explicitly asks.

The session cookie comes from `$AOC_SESSION` or a `.aoc-session` file (repo
root or `$HOME`). `.aoc-session`, `day*/*.txt` and `day*/*.expected` are
gitignored — never commit any of them, and never print the cookie.

## Running & verifying a solution

```bash
./run.py <day> <part> --example     # run on part<N>.example.txt
./run.py <day> <part> --example 2   # run on part<N>.example.2.txt
./run.py <day> <part>               # run on input.txt
./run.py <day> <part> --save        # record the answer as part<N>.expected
./run.py <day> <part> --no-verify
./run.py <day> <part> --all         # regression: that part's examples + real
./run.py <day> --all                # regression: all parts of a day
./run.py --all                      # regression: every day
```

Alternate implementations of the same part live in
`part<N><letter>.chatter` (e.g. `part2a.chatter`). They reuse the base
part's inputs and expected files. Run with `./run.py <day> 2a`. A `.slow`
marker follows the variant suffix (`part<N><letter>.slow`).

Scripts read their input via `get_input` from `util/io.chatter`.

Final answers MUST be printed as `ANSWER: <value>` on their own line. All
other `say` output is treated as debug; `run.py` echoes it back prefixed
with `[debug]` on stderr and ignores it for verification.

If no expected file exists, `run.py` prints the answer plus the exact
shell command to record it.

### Slow parts (skip in regressions)

If a `day<NN>/part<N>.slow` file is present, `run.py` **skips** that
part by default and prints the marker's contents as the reason. This is
the mechanism for marking solutions that are correct but take minutes
(or longer) to run, so they don't pollute casual reruns or regression
sweeps.

  - To run anyway: `./run.py <day> <part> --force-slow`
    (`--all` also skips slow parts unless given `--force-slow`)
  - To mark a part slow: create the marker with a short note, e.g.
    `echo "Mariani-Silver; ~3min on example" > day02/part2.slow`
  - **AI / assistant guidance:** never run a `.slow` part as part of
    a regression, verification sweep, or "just check it still works"
    flow. Only run it when the user explicitly asks for that part.

`run.py` invokes the local Chatter checkout via
`$CHATTER_HOME/node_modules/.bin/ts-node` (default
`CHATTER_HOME=/Users/jxbaker/dev/chatter-lang`). Set `CHATTER_CMD` to override.

## Layout

```
day<NN>/
  part1.chatter           part2.chatter
  input.txt                                       # shared real input (gitignored)
  part1.example.txt       part2.example.txt       # gitignored
  part1.expected          part2.expected          # gitignored
  part1.example.expected  part2.example.expected  # gitignored
```

## Conventions

- One directory per day, zero-padded: `day01`, `day02`, ...
- Solutions are written by hand in `.chatter`. Do not auto-generate solution
  code.

## Language notes (Chatter)

- Reads like English: `constant foo is 5`, `say "hello"`, `if x is 5 then`.
- `it` is a function-scoped register holding the result of the last
  statement; `say` does **not** update it.
- `constant` bindings are immutable; reassignment is a compile error.
- Strict equality: comparing a number to a string is a runtime error.
- Mixing `and`/`or` at the same precedence level requires parentheses.
- Golden tests live in `/Users/jxbaker/dev/chatter-lang/tests/chatter/` —
  `<name>.chatter` + `<name>.expected`.

## When extending bootstrap.py

- Input: `GET https://adventofcode.com/<year>/day/<n>/input` with
  `Cookie: session=<token>`; puzzle page: same URL without `/input`.
- Be gentle with the server: keep fetched files, never poll, and don't
  request a day before it unlocks (midnight EST).
