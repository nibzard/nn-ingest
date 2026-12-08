"""Build the typed records of the statements of one act, check them, and print the counts.

Usage: python3 -I build.py UNITS.json OUT.json
"""
import json
import runpy
import sys
from collections import Counter
from pathlib import Path

KINDS = {"scope", "definition", "rule", "sanction", "power", "delegation", "reference", "schedule",
         "repeal", "status", "meta"}
MODALITIES = {"MUST", "MUST_NOT", "MAY", "RIGHT", "POWER", "STATUS", "PENALTY", "NONE"}
EVALUATIONS = {"computable", "other_law", "needs_finding", "not_evaluable"}
SOURCES = {"act", "other_law", "facts"}
TYPES = {"ambiguity", "source_error", "open_term", "undefined_term", "gap", "defect", "convention",
         "implicit_actor"}
SETTLED = {"source", "context", "usage", "no"}
WEAKEST = {"no": 0, "usage": 1, "context": 2, "source": 3}
CLASSES = ("direct", "choice", "no_rule")


def check(units, records, issues):
    ids = [unit["id"] for unit in units]
    assert len(set(ids)) == len(ids), "a unit id is not unique"
    assert set(ids) == set(records), (set(ids) - set(records), set(records) - set(ids))
    linked = {}
    for key, iss in issues.items():
        assert iss["type"] in TYPES, key
        assert iss["units"] and all(u in ids for u in iss["units"]), key
        if iss["forces_choice"]:
            assert len(iss["readings"]) >= 2 and isinstance(iss["selected"], int), key
            assert 0 <= iss["selected"] < len(iss["readings"]), key
            assert iss["settled"] in SETTLED and iss["weight"] in {"high", "low"}, key
        else:
            assert not iss["readings"], key
        for unit_id in iss["units"]:
            linked.setdefault(unit_id, []).append(key)
    for unit_id, rec in records.items():
        assert rec["kind"] in KINDS and rec["modality"] in MODALITIES, unit_id
        assert rec["evaluation"] in EVALUATIONS, unit_id
        assert all(c["source"] in SOURCES for c in rec["conditions"] + rec["exceptions"]), unit_id
        assert sorted(rec["issues"]) == sorted(linked.get(unit_id, [])), unit_id
        forcing = [issues[k] for k in rec["issues"] if issues[k]["forces_choice"]]
        expected = "no_rule" if rec["kind"] == "meta" else ("choice" if forcing else "direct")
        assert rec["classification"] == expected, (unit_id, rec["classification"], expected)
        if rec["modality"] not in {"NONE", "STATUS"}:
            assert rec["actor"], unit_id


def counts(records, issues):
    out = {"statements": len(records)}
    out["class"] = Counter(rec["classification"] for rec in records.values())
    out["kind"] = Counter(f"{r['kind']}/{r['classification']}" for r in records.values())
    out["evaluation"] = Counter(rec["evaluation"] for rec in records.values())
    choice = {u: rec for u, rec in records.items() if rec["classification"] == "choice"}
    out["settled"] = Counter(
        min((issues[k]["settled"] for k in rec["issues"] if issues[k]["forces_choice"]), key=WEAKEST.get)
        for rec in choice.values())
    out["weight"] = Counter(
        min((issues[k]["weight"] for k in rec["issues"] if issues[k]["forces_choice"]) or ["high"],
            key={"high": 0, "low": 1}.get)
        for rec in choice.values())
    out["issues"] = Counter(iss["type"] for iss in issues.values())
    flagged = {}
    for iss in issues.values():
        if not iss["forces_choice"]:
            flagged.setdefault(iss["type"], set()).update(iss["units"])
    out["flag_units"] = Counter({flag_type: len(unit_ids) for flag_type, unit_ids in flagged.items()})
    out["external_units"] = sum(
        1 for rec in records.values()
        if any(link["external"] for link in rec["links"])
        or any(c["source"] == "other_law" for c in rec["conditions"] + rec["exceptions"]))
    return out


def main():
    units = json.load(open(sys.argv[1], encoding="utf-8"))
    data = runpy.run_path(str(Path(__file__).with_name("annotations.py")))
    records, issues = data["RECORDS"], data["ISSUES"]
    check(units, records, issues)
    total = counts(records, issues)
    result = {
        "act": data["ACT"],
        "statements": [dict(unit, record=records[unit["id"]]) for unit in units],
        "issues": issues,
        "counts": {k: dict(v) if isinstance(v, Counter) else v for k, v in total.items()},
    }
    json.dump(result, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{total['statements']} statements: " + ", ".join(f"{c} {total['class'][c]}" for c in CLASSES))
    print("by kind:")
    for kind in sorted(KINDS):
        row = [total["kind"][f"{kind}/{c}"] for c in CLASSES]
        if any(row):
            print(f"  {kind:12} " + "  ".join(f"{c} {n}" for c, n in zip(CLASSES, row)))
    print("evaluation: " + ", ".join(f"{e} {total['evaluation'][e]}" for e in sorted(EVALUATIONS)))
    print("choice, by how it is settled: "
          + ", ".join(f"{s} {total['settled'][s]}" for s in ("source", "context", "usage", "no")))
    print("choice, by weight: high {}, low {}".format(total["weight"]["high"], total["weight"]["low"]))
    print("issues: " + ", ".join(f"{t} {n}" for t, n in sorted(total["issues"].items())))
    print("statements with a flag (a statement can have several flags):")
    for flag_type in sorted(TYPES - {"ambiguity", "source_error"}):
        print(f"  {flag_type:16} {total['flag_units'][flag_type]}")
    print(f"  {'other law':16} {total['external_units']}")
    print("choices:")
    for unit in units:
        rec = records[unit["id"]]
        if rec["classification"] == "choice":
            keys = [k for k in rec["issues"] if issues[k]["forces_choice"]]
            print(f"  {unit['id']:16} {', '.join(keys):8} "
                  + "; ".join(f"{k}: {issues[k]['settled']}, {issues[k]['weight']}" for k in keys))


main()
