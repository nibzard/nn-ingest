"""The replay: the base act and the record files give the consolidated text of 2004.

The record files are in the directory "replay", in the order of ORDER. Each file must exist. The
program applies the files that the command line names (without the extension), or all of them. The
record file of the base act holds only the repairs of the dataset text of the base act. The last two
files hold the editorial pass: the program editorial.py writes them from the consolidated text.

    python3 replay.py                         all the record files, then the comparison
    python3 replay.py 1995-54 1995-65         some record files, then the comparison
    python3 replay.py --show 3 7.a            also print these articles of the result
    python3 replay.py --dump FILE             also write the result as text

The result goes to the comparison with the official consolidated text, NN 137/2004: each article
(compare.py), and the whole text as words. The comparison writes its report to build/replay-report.txt
and prints the counts.
"""
from __future__ import annotations

import sys
from pathlib import Path

import actmodel
import compare
import engine
import records
import sources

HERE = Path(__file__).resolve().parent
SOURCE, REPLAY = HERE / "source", HERE / "replay"
BASE_ACT = "1995-38"
AMENDMENTS = ["1995-54", "1995-65", "2001-17", "2001-82", "2003-114", "2003-142", "2004-30"]
EDITORIAL, EDITORIAL_TEXT = "editorial", "editorial-text"
ORDER = [BASE_ACT, *AMENDMENTS, EDITORIAL, EDITORIAL_TEXT]
BASE = SOURCE / "nn-38-1995-act-758.base.md"
OFFICIAL = SOURCE / "nn-137-2004-act-2415.consolidated.md"


def base_repairs() -> list[tuple[str, str, str]]:
    return [repair for part in records.read_file(str(REPLAY / f"{BASE_ACT}.replay")) for repair in part.repairs]


def replay(tags: list[str], watch=None) -> tuple[actmodel.Act, list[str], list[str]]:
    """Applies the record files. WATCH, when given, is called with (tag, record, engine) before the first
    record (record is None) and after each record."""
    repairs = base_repairs()
    act = actmodel.parse_act_base(sources.repair(actmodel.read(str(BASE)), repairs))
    log, engine_ = [], engine.Engine(act)
    if watch:
        watch(BASE_ACT, None, engine_)
    for tag in tags:
        if tag == BASE_ACT:
            log.append(f"{tag}: repairs of the base act {len(repairs)}")
            continue
        path = REPLAY / f"{tag}.replay"
        if not path.exists():
            log.append(f"{tag}: no record file")
            continue
        found, errors, stats, units = records.collect(str(path), str(SOURCE))
        engine_.run(tag, found, units, watch)
        for error in errors:
            log.append(f"ERROR {error}")
        for error in engine_.errors:
            log.append(f"ENGINE {error}")
        for note in engine_.notes:
            log.append(f"ORDER {note}")
        for note in engine_.already:
            log.append(f"ALREADY {note}")
        for note in engine_.adjust:
            log.append(f"ADJUST {note}")
        log.append(f"{tag}: blocks {stats['blocks']} | records {stats['records']} | manual blocks {stats['manual_blocks']}"
                   f" | skip lines {stats['skip']} | uncovered parts {stats['uncovered']} | engine {dict(engine_.counts)}")
        engine_.errors, engine_.notes, engine_.already, engine_.adjust = [], [], [], []
        engine_.counts = engine_.counts.__class__()
    return act, log, engine_.errors


def main() -> int:
    args = sys.argv[1:]
    show, dump, tags = [], None, []
    index = 0
    while index < len(args):
        if args[index] == "--show":
            show = args[index + 1].split(",")
            index += 2
        elif args[index] == "--dump":
            dump = args[index + 1]
            index += 2
        else:
            tags.append(args[index])
            index += 1
    act, log, _ = replay(tags or ORDER)
    for line in log:
        print(line)
    text = actmodel.render(act)
    if dump:
        Path(dump).write_text(text, encoding="utf-8")
    for label in show:
        for article in act.articles:
            if article.label == label:
                print(actmodel.render(actmodel.Act(articles=[article])), end="")
    Path("build").mkdir(exist_ok=True)
    Path("build/replayed.txt").write_text(text, encoding="utf-8")
    official = actmodel.parse_act_consolidated(actmodel.read(str(OFFICIAL)))
    counts, report = compare.compare(compare.load("build/replayed.txt"), official)
    differences = compare.whole(Path("build/replayed.txt"), OFFICIAL)
    counts["text_spans"] = len(differences)
    report[0:0] = [f"BLOCKS {line}" for line in differences]
    Path("build/replay-report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("articles:", len(act.articles), "| official:", len(official.articles))
    print("comparison:", dict(counts))
    print("report: build/replay-report.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
