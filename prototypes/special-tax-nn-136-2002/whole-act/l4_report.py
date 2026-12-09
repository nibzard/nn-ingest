"""Print the JSON output of an L4 command as lines for the log of the test.

Usage: python3 -I l4_report.py check < check.json
       python3 -I l4_report.py run FILE.l4 < run.json

Each result of a run is one line, "label = value". The label is the comment line above the directive
in FILE.l4. The diagnostics that are not results follow in a compact form.
"""
import json
import re
import sys

SEVERITY = {
    "DiagnosticSeverity_Error": "Erro",
    "DiagnosticSeverity_Warning": "Warn",
    "DiagnosticSeverity_Information": "Info",
}


def compact(text):
    return re.sub(r"\s+", " ", text).strip()


def diagnostics(data):
    """Give (range, severity, code, message) for each diagnostic of the JSON output."""
    text = "\n".join(d if isinstance(d, str) else json.dumps(d) for d in data.get("diagnostics", []))
    out = []
    for block in text.split("\nFile:     ")[1:]:
        fields = dict(re.findall(r"^  (Range|Severity|Code):\s*(\S+)", block, flags=re.M))
        message = re.search(r"^  Message: ?(.*)$", block, flags=re.S | re.M)
        out.append((
            fields.get("Range", "?"),
            SEVERITY.get(fields.get("Severity", ""), fields.get("Severity", "?")),
            fields.get("Code", "?"),
            compact(message.group(1)) if message else "",
        ))
    return out


def label(source, line):
    """Give the comment line above a line of the L4 file, or "line N" when there is none."""
    if line >= 2 and source[line - 2].startswith("-- ") and source[line - 2] != "--":
        return source[line - 2][3:].strip()
    return f"line {line}"


def value_of(result):
    kind = result.get("kind")
    if kind == "refused":
        return "The model refuses to answer: " + str(result.get("reason"))
    if kind == "assertion":
        return "assertion satisfied" if result.get("value") else "assertion failed"
    if kind == "error":
        return "ERROR: " + compact(str(result.get("value")))
    got = result.get("value")
    if isinstance(got, bool):
        return "TRUE" if got else "FALSE"
    return compact(json.dumps(got, ensure_ascii=False)) if not isinstance(got, str) else compact(got)


def main():
    mode = sys.argv[1]
    text = sys.stdin.read()
    try:
        data = json.loads(text)
    except ValueError:
        print(compact(text) or "no output from l4")
        return
    print(f"ok: {str(data.get('ok')).lower()}")
    diags = diagnostics(data)
    if mode == "run":
        source = open(sys.argv[2], encoding="utf-8").read().split("\n")
        results = data.get("results", [])
        for result in results:
            line = int(result["range"].split(":")[1])
            print(f"{label(source, line)} = {value_of(result)}")
        print(f"evaluations: {len(results)}")
        diags = [d for d in diags if d[2] != "eval/result"]
        print(f"diagnostics that are not results: {len(diags)}")
    else:
        print(f"diagnostics: {len(diags)}")
    for where, severity, code, message in diags:
        print(f"{where} {severity} {code} | {message}")


main()
