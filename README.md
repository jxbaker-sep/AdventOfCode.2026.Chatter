# Advent of Code 2026 — in Chatter

Solutions to the [Advent of Code 2026](https://adventofcode.com/2026) puzzles
written by hand in [Chatter](https://github.com/jxbaker/chatter).

## Layout

```
day01/
  part1.chatter           part2.chatter
  input.txt                                  (shared by both parts)
  part1.example.txt       part2.example.txt
  part1.expected          part2.expected
  part1.example.expected  part2.example.expected
util/                     shared Chatter helpers
```

Everything except the `.chatter` files (and any `.slow` markers) in a day's
directory is gitignored; Advent of Code asks that inputs and puzzle text not
be republished.

## Bootstrapping a day

```bash
./bootstrap.py 1                # scaffolds day01/ and downloads the input
./bootstrap.py 1                # again after solving part 1: gets part 2's example
./bootstrap.py 1 --force        # overwrite existing files, INCLUDING solutions
./bootstrap.py 1 --no-download  # scaffold only
```

Examples and their answers are extracted from the puzzle page heuristically,
so check them. For extra worked examples, create `part1.example.1.txt` /
`part1.example.1.expected` etc. by hand.

### Session cookie

To download inputs, the script needs your `session` cookie. Get it from your
browser devtools (Application → Cookies on https://adventofcode.com after
logging in), then either:

```bash
export AOC_SESSION='your-cookie-here'
# — or —
echo 'your-cookie-here' > .aoc-session   # gitignored
```

There are no Python package dependencies.

## Running & verifying a solution

```bash
./run.py 1 1 --example     # run day01/part1.chatter on part1.example.txt
./run.py 1 1 --example 2   # run on part1.example.2.txt
./run.py 1 1               # run on the real input
./run.py 1 1 --save        # record the answer as part1.expected
./run.py 1 1 --no-verify   # just run; don't check against an expected file
./run.py 1 2 --all         # regression: part 2's examples and real input
./run.py 1 --all           # regression: every part of day 1
./run.py --all             # regression: every day
./check.py util/io.chatter # check that a single file parses and loads
```

The script receives the input path as `argv[0]`; `get_input` from
`util/io.chatter` wraps reading it. `get_extra_input` reads the sibling
`.extras.txt` file (e.g. `input.extras.txt`, `part1.example.extras.txt`), for
puzzles whose parameters differ between the example and the real input.

The script must print the final answer on its own line:

```chatter
say "ANSWER:", value
```

Any other `say` output is treated as debug — `run.py` reprints it as
`  [debug] …` on stderr but ignores it when checking the answer.

If no expected file exists yet, `run.py` prints the answer, copies it to the
clipboard, and shows the command to record it.

### Regressions

`--all` runs every input that has an expected file and prints a pass/fail
summary, exiting with status 1 if anything failed. Debug output is shown only
for failures. Parts with a `.slow` marker are skipped unless `--force-slow` is
given. Day-wide and full regressions include alternate implementations
(`part2a.chatter`); `./run.py 1 2 --all` runs just `part2.chatter`.

### Chatter location

The scripts invoke Chatter from `$CHATTER_HOME` (default
`/Users/jxbaker/dev/chatter-lang`). To override the runner entirely, set
`CHATTER_CMD="node /path/to/cli.js"` (or similar).
