from __future__ import annotations

import json
from pathlib import Path

from nn_ingest.domain.models import ActMetadata, GazettePart
from nn_ingest.domain.ports import ArtifactStore


class JsonFileArtifactStore(ArtifactStore):
    def __init__(self, root: Path) -> None:
        self._root = root

    def write_issue_manifest(
        self,
        *,
        part: GazettePart,
        year: int,
        issue_number: int,
        act_numbers: tuple[str, ...],
        act_count: int,
        completed: bool,
    ) -> Path:
        issue_dir = self._issue_dir(part, year, issue_number)
        issue_dir.mkdir(parents=True, exist_ok=True)

        issue_summary = {
            "part": part.value,
            "year": year,
            "number": issue_number,
            "act_numbers": list(act_numbers),
            "act_count": act_count,
            "status": "complete" if completed else "partial",
        }
        output_path = issue_dir / "issue.json"
        output_path.write_text(
            json.dumps(issue_summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return output_path

    def write_act(self, act: ActMetadata) -> Path:
        acts_dir = self._issue_dir(
            act.identifier.part,
            act.identifier.year,
            act.identifier.issue_number,
        ) / "acts"
        acts_dir.mkdir(parents=True, exist_ok=True)
        act_path = acts_dir / f"{_safe_act_filename(act.identifier.act_number)}.json"
        act_path.write_text(
            json.dumps(act.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return act_path

    def write_year_index(self, year: int, file_format: str, content: bytes) -> Path:
        index_dir = self._root / "indexes"
        index_dir.mkdir(parents=True, exist_ok=True)
        output_path = index_dir / f"{year}.{file_format}"
        output_path.write_bytes(content)
        return output_path

    def _issue_dir(self, part: GazettePart, year: int, issue_number: int) -> Path:
        return self._root / "raw" / part.value.lower() / str(year) / f"issue-{issue_number}"


def _safe_act_filename(act_number: str) -> str:
    return act_number.replace("/", "__")
