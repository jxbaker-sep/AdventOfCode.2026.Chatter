import re
import sys

from z3 import Real, Solver, sat

path = "input.txt"
target = "X"

points = {}


def point(label):
    if label not in points:
        points[label] = (Real(f"{label}.x"), Real(f"{label}.y"))
    return points[label]


solver = Solver()
for n, line in enumerate(open(path), 1):
    line = line.strip()
    if not line:
        continue
    if m := re.fullmatch(r"(\w+) is at (-?\d+),(-?\d+)", line):
        x, y = point(m[1])
        solver.add(x == int(m[2]), y == int(m[3]))
    elif m := re.fullmatch(r"(\w+) is ([+-]\d+),([+-]\d+) from (\w+)", line):
        (x, y), (fx, fy) = point(m[1]), point(m[4])
        solver.add(x == fx + int(m[2]), y == fy + int(m[3]))
    elif m := re.fullmatch(r"(\w+) is between (\w+) and (\w+)", line):
        (x, y), (ax, ay), (bx, by) = point(m[1]), point(m[2]), point(m[3])
        solver.add(2 * x == ax + bx, 2 * y == ay + by)
    else:
        sys.exit(f"line {n}: unrecognised rule: {line!r}")

if target not in points:
    sys.exit(f"{target} does not appear in {path}")
if solver.check() != sat:
    sys.exit("rules are contradictory (unsat)")

model = solver.model()
tx, ty = points[target]
ans = (model.eval(tx, model_completion=True), model.eval(ty, model_completion=True))

print(f"{ans[0]},{ans[1]}")
