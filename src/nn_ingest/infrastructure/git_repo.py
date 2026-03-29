from __future__ import annotations

import os
import subprocess
from pathlib import Path

from nn_ingest.domain.models import StoredActRecord


class GitMaterializer:
    def __init__(
        self,
        repo_dir: Path,
        *,
        user_name: str = "nn-ingest",
        user_email: str = "nn-ingest@example.invalid",
    ) -> None:
        self._repo_dir = repo_dir
        self._user_name = user_name
        self._user_email = user_email

    def ensure_repo(self) -> None:
        self._repo_dir.mkdir(parents=True, exist_ok=True)
        if not (self._repo_dir / ".git").exists():
            self._run_git("init")
        self._ensure_local_config("user.name", self._user_name)
        self._ensure_local_config("user.email", self._user_email)

    def materialize(self, record: StoredActRecord) -> str:
        self.ensure_repo()
        relative_path = self._relative_path(record)
        full_path = self._repo_dir / relative_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(self._render_markdown(record), encoding="utf-8")

        self._run_git("add", str(relative_path))
        has_changes = self._git_status_has_cached_changes(relative_path)
        if not has_changes:
            existing_sha = self._last_commit_for_path(relative_path)
            if existing_sha:
                return existing_sha
            raise RuntimeError(f"File {relative_path} is staged clean but has no commit history")

        commit_date = self._commit_date(record)
        env = os.environ.copy()
        env["GIT_AUTHOR_DATE"] = commit_date
        env["GIT_COMMITTER_DATE"] = commit_date
        self._run_git("commit", "-m", self._commit_message(record), "--", str(relative_path), env=env)
        return self._run_git("rev-parse", "HEAD").strip()

    def _relative_path(self, record: StoredActRecord) -> Path:
        act = record.metadata.identifier
        return (
            Path("acts")
            / act.part.value.lower()
            / str(act.year)
            / f"issue-{act.issue_number}"
            / f"{_safe_act_filename(act.act_number)}.md"
        )

    def _render_markdown(self, record: StoredActRecord) -> str:
        metadata = record.metadata
        identifier = metadata.identifier
        lines = [
            "---",
            f'part: "{identifier.part.value}"',
            f"year: {identifier.year}",
            f"issue_number: {identifier.issue_number}",
            f'act_number: "{identifier.act_number}"',
            f'eli: "{metadata.eli}"',
            f'title: "{_yaml_escape(metadata.title)}"',
            f'publication_date: "{metadata.publication_date or ""}"',
            f'document_date: "{metadata.document_date or ""}"',
            f'document_type_iri: "{metadata.document_type_iri or ""}"',
            f'passed_by_iri: "{metadata.passed_by_iri or ""}"',
            f'canonical_url: "{metadata.canonical_url or ""}"',
            f'pdf_url: "{metadata.pdf_url or ""}"',
        ]
        if metadata.amendment_hint:
            lines.extend(
                [
                    f'amendment_kind: "{metadata.amendment_hint.kind.value}"',
                    f'amended_title_guess: "{_yaml_escape(metadata.amendment_hint.target_title_guess or "")}"',
                ]
            )
        if record.amendment_resolution:
            lines.extend(
                [
                    f'resolved_target_eli: "{record.amendment_resolution.target_eli}"',
                    f'resolved_target_title: "{_yaml_escape(record.amendment_resolution.target_title)}"',
                    f'resolution_confidence: "{record.amendment_resolution.confidence}"',
                    f'resolution_method: "{record.amendment_resolution.method}"',
                ]
            )
        lines.extend(
            [
                f'raw_path: "{record.raw_path or ""}"',
                "---",
                "",
                f"# {metadata.title}",
                "",
                f"- ELI: {metadata.eli}",
            ]
        )
        if metadata.canonical_url:
            lines.append(f"- Canonical source: {metadata.canonical_url}")
        if metadata.pdf_url:
            lines.append(f"- PDF: {metadata.pdf_url}")
        if metadata.amendment_hint:
            lines.append(f"- Amendment kind: {metadata.amendment_hint.kind.value}")
            if metadata.amendment_hint.target_title_guess:
                lines.append(f"- Amended title guess: {metadata.amendment_hint.target_title_guess}")
        if record.amendment_resolution:
            lines.append(f"- Resolved target: {record.amendment_resolution.target_title}")
            lines.append(f"- Resolved target ELI: {record.amendment_resolution.target_eli}")
            lines.append(
                f"- Resolution: {record.amendment_resolution.method} ({record.amendment_resolution.confidence})"
            )
        if record.raw_path:
            lines.append(f"- Raw metadata: {record.raw_path}")
        lines.append("")
        return "\n".join(lines)

    def _commit_date(self, record: StoredActRecord) -> str:
        date_value = record.metadata.publication_date or record.metadata.document_date
        if not date_value:
            return "1970-01-01T00:00:00+00:00"
        return f"{date_value}T12:00:00+00:00"

    def _commit_message(self, record: StoredActRecord) -> str:
        identifier = record.metadata.identifier
        title = record.metadata.title.strip()
        return f"act({identifier.part.value} {identifier.year}/{identifier.issue_number}): {identifier.act_number} {title}"

    def _ensure_local_config(self, key: str, value: str) -> None:
        result = subprocess.run(
            ["git", "config", "--local", "--get", key],
            cwd=self._repo_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 or not result.stdout.strip():
            self._run_git("config", "--local", key, value)

    def _git_status_has_cached_changes(self, relative_path: Path) -> bool:
        result = subprocess.run(
            ["git", "diff", "--cached", "--quiet", "--", str(relative_path)],
            cwd=self._repo_dir,
            check=False,
        )
        return result.returncode == 1

    def _last_commit_for_path(self, relative_path: Path) -> str | None:
        result = subprocess.run(
            ["git", "log", "-n", "1", "--format=%H", "--", str(relative_path)],
            cwd=self._repo_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        sha = result.stdout.strip()
        return sha or None

    def _run_git(self, *args: str, env: dict[str, str] | None = None) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=self._repo_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip() or f"git {' '.join(args)} failed")
        return result.stdout


def _yaml_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _safe_act_filename(act_number: str) -> str:
    return act_number.replace("/", "__")
