"""Change one numeric constant at a time in the L4 model and tell which check sees the change.

Usage: L4_BIN=/path/to/l4 python3 -I mutate.py WORK_DIR [--list | --all | N ...]

The script copies the L4 files and the scripts of the test to WORK_DIR, and it writes the grid of inputs
of sweep_gen.py there. For each numeric constant in the code of the model it makes two copies of the
model: one with the constant larger by one unit and one with the constant smaller by one unit. A unit is
1, 0.01 for a decimal, or one percentage point. Then the script runs run-l4.sh (the check of L4 and the
test cases) and the grid. A change is "seen" when l4 check reports a diagnostic, when a test case or a
trace gives another result, when a run has another exit code, or when one point of the grid gives another
value.

A full run takes about 15 minutes when three processes share the list of constants. "--list" gives the
number of each constant. WORK_DIR must be a new directory. The script writes its results in
WORK_DIR/results.json.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
L4 = os.environ.get("L4_BIN", "l4")
MODEL = "cijeli_zakon.l4"
FILES = [MODEL, "GeneralTaxActStub.l4", "CustomsActStub.l4", "uredba_ministra.l4", "sam_zakon.l4", "l4-facts.l4",
         "run-l4.sh", "l4_report.py"]


def tokens(lines):
    """Give (line index, start, end) of each numeric constant in the code of the model.

    The model is the part of the file that follows a comment line that starts with "art" or "preamble". The
    test data and the test directives are not in the count. Strings, names in backticks, and "@ref" lines
    are not in the count.
    """
    out = []
    zone = "model"
    for n, line in enumerate(lines):
        if line.startswith("--"):
            text = line[2:].strip()
            if text.startswith("Test data"):
                zone = "data"
            elif text.startswith("Test"):
                zone = "test"
            elif text.startswith(("art", "preamble")):
                zone = "model"
            continue
        if zone != "model" or line.lstrip().startswith(("#", "@")):
            continue
        masked = re.sub(r'"[^"]*"|`[^`]*`', lambda m: " " * len(m.group()), line)
        out += [(n, m.start(), m.end()) for m in re.finditer(r"(?<![\w.])\d[\d_]*(\.\d+)?%?", masked)]
    return out


def changed(tok, step):
    """Give the constant changed by one unit in the direction of step (+1 or -1)."""
    if tok.endswith("%"):
        return f"{Decimal(tok[:-1]) + step}%"
    if "." in tok:
        return f"{Decimal(tok) + step * Decimal('0.01'):.2f}"
    value = int(tok.replace("_", "")) + step
    return f"{value:,}".replace(",", "_") if "_" in tok else str(value)


def l4(path):
    """Run "l4 run --json" on a file. Give (exit code, the parsed JSON or the raw text)."""
    run = subprocess.run([L4, "run", "--json", path], cwd=HERE, capture_output=True, text=True, timeout=120)
    try:
        return run.returncode, json.loads(run.stdout)
    except json.JSONDecodeError:
        return run.returncode, run.stdout + run.stderr


def grid_values(path):
    """Give the values of the grid as {label: value} for a copy of the model."""
    code, data = l4(f"{path}/sweep.l4")
    run = subprocess.run([sys.executable, "-I", f"{HERE}/l4_report.py", "run", f"{path}/sweep.l4"],
                         input=json.dumps(data), capture_output=True, text=True)
    return dict(re.findall(r"^(Sweep\w+\.\w+) = (.*)$", run.stdout, flags=re.M))


def sweep_source(work):
    """Write the grid of inputs in WORK_DIR/sweep-src, with a copy of the L4 files that it imports."""
    out = f"{work}/sweep-src"
    os.makedirs(out)
    for name in FILES[:3]:
        shutil.copy(f"{HERE}/{name}", out)
    subprocess.run([sys.executable, "-I", f"{HERE}/sweep_gen.py", out], check=True)
    return out


def fresh(directory, sweep):
    """Copy the files of the test and the grid to a new directory."""
    os.makedirs(directory)
    for name in FILES + ["sweep.l4"]:
        shutil.copy(f"{sweep if name == 'sweep.l4' else HERE}/{name}", directory)


def tests(directory):
    """Run run-l4.sh on the files of a directory and read the counts of check_log.py."""
    with open(f"{directory}/l4.log", "w", encoding="utf-8") as f:
        subprocess.run(["bash", f"{directory}/run-l4.sh"], stdout=f, stderr=subprocess.STDOUT, timeout=600)
    run = subprocess.run([sys.executable, "-I", f"{HERE}/check_log.py", "--l4", f"{directory}/l4.log"],
                         capture_output=True, text=True)
    text = run.stdout

    def count(pattern):
        m = re.search(pattern, text)
        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)

    return {
        "check": count(r"pass l4 check with no diagnostic: (\d+) of (\d+)"),
        "shared": count(r"model with the expected value: (\d+) of (\d+)\n"),
        "only": count(r"L4-only results with the expected value: (\d+) of (\d+)"),
        "runs": count(r"with the expected exit code: (\d+) of (\d+)"),
    }


def main():
    work = os.path.abspath(sys.argv[1])
    source = open(f"{HERE}/{MODEL}", encoding="utf-8").read().split("\n")
    found = tokens(source)
    if sys.argv[2] == "--list":
        for i, (n, a, b) in enumerate(found):
            print(f"{i:>4} line {n + 1:>5} {source[n][a:b]:>10}  {source[n].strip()[:100]}")
        print("constants:", len(found))
        return
    sweep = sweep_source(work)
    base = f"{work}/base"
    fresh(base, sweep)
    baseline = grid_values(base)
    expected = tests(base)
    print(f"baseline: grid points {len(baseline)} | tests {expected}", flush=True)
    picked = range(len(found)) if sys.argv[2] == "--all" else [int(x) for x in sys.argv[2:]]
    results = []
    start = time.time()
    for i in picked:
        n, a, b = found[i]
        for step, sign in [(1, "up"), (-1, "down")]:
            lines = list(source)
            new = changed(source[n][a:b], step)
            lines[n] = source[n][:a] + new + source[n][b:]
            directory = f"{work}/m{i:03d}{sign}"
            fresh(directory, sweep)
            open(f"{directory}/{MODEL}", "w", encoding="utf-8").write("\n".join(lines))
            got = tests(directory)
            by = [name for name in expected if got[name][0] < expected[name][0]]
            grid = 0
            if not by:
                now = grid_values(directory)
                grid = sum(1 for k in baseline if now.get(k) != baseline[k]) + len(set(now) - set(baseline))
            seen = "check" if "check" in by else "tests" if by else "grid" if grid else "NONE"
            results.append({"n": i, "line": n + 1, "old": source[n][a:b], "new": new, "direction": sign,
                            "tests": got, "seen": seen, "by": by, "grid_points": grid})
            print(f"{i:>4} {sign:<4} line {n + 1:>5} {source[n][a:b]:>9} -> {new:<10} {seen:<6} {','.join(by):<18}"
                  f" grid {grid:>3}  {source[n].strip()[:60]}", flush=True)
    json.dump(results, open(f"{work}/results.json", "w"), indent=1)
    seen = {}
    for row in results:
        seen[row["seen"]] = seen.get(row["seen"], 0) + 1
    unseen = sorted({row["n"] for row in results if row["seen"] == "NONE"})
    print(f"changes: {len(results)} | {seen} | constants with a change that no check sees: {len(unseen)} {unseen}"
          f" | {time.time() - start:.0f} s")


main()
