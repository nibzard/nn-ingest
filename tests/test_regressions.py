from __future__ import annotations

import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from nn_ingest.domain.models import ActIdentifier, ActMetadata, AmendmentHint, AmendmentKind, GazettePart, StoredActRecord
from nn_ingest.infrastructure.git_repo import GitMaterializer
from nn_ingest.infrastructure.sqlite_repository import SqliteMetadataRepository


def make_act(
    *,
    act_number: str,
    title: str,
    amendment_hint: AmendmentHint | None = None,
) -> ActMetadata:
    return ActMetadata(
        identifier=ActIdentifier(
            part=GazettePart.SL,
            year=2026,
            issue_number=1,
            act_number=act_number,
        ),
        eli=f"https://example.test/{act_number}",
        title=title,
        document_type_iri=None,
        passed_by_iri=None,
        publication_date="2026-01-01",
        document_date="2025-12-31",
        pdf_url=None,
        amendment_hint=amendment_hint,
        embodiments=(),
        raw_jsonld=(),
    )


class SqliteMetadataRepositoryTests(unittest.TestCase):
    def test_refresh_clears_stale_amendment_resolution(self) -> None:
        with TemporaryDirectory() as tmpdir:
            repository = SqliteMetadataRepository(Path(tmpdir) / "db.sqlite3")
            repository.save_act(act=make_act(act_number="1", title="Law on Something"), position=1, raw_path=None)
            repository.save_act(
                act=make_act(
                    act_number="2",
                    title="Law on Amendments to the Law on Something",
                    amendment_hint=AmendmentHint(
                        kind=AmendmentKind.AMENDMENT,
                        target_title_guess="Law on Something",
                    ),
                ),
                position=2,
                raw_path=None,
            )

            resolved = repository.resolve_amendments(
                part=GazettePart.SL,
                year=2026,
                issue_number=1,
            )
            self.assertEqual(resolved, 1)

            repository.save_act(
                act=make_act(
                    act_number="2",
                    title="Completely Different Title",
                    amendment_hint=None,
                ),
                position=2,
                raw_path=None,
            )

            records = repository.list_acts_for_git_materialization(
                part=GazettePart.SL,
                year=2026,
                issue_number=1,
                only_unmaterialized=False,
            )
            amendment_record = next(record for record in records if record.metadata.identifier.act_number == "2")

            self.assertIsNone(amendment_record.metadata.amendment_hint)
            self.assertIsNone(amendment_record.amendment_resolution)

            repository.close()

    def test_refresh_marks_materialization_pending(self) -> None:
        with TemporaryDirectory() as tmpdir:
            repository = SqliteMetadataRepository(Path(tmpdir) / "db.sqlite3")
            act = make_act(act_number="1", title="Original Title")
            repository.save_act(act=act, position=1, raw_path=None)
            repository.mark_git_materialized(identifier=act.identifier, commit_sha="abc123")

            repository.save_act(
                act=make_act(act_number="1", title="Updated Title"),
                position=1,
                raw_path=None,
            )

            pending = repository.list_acts_for_git_materialization(
                part=GazettePart.SL,
                year=2026,
                issue_number=1,
                only_unmaterialized=True,
            )

            self.assertEqual([record.metadata.identifier.act_number for record in pending], ["1"])

            repository.close()


class GitMaterializerTests(unittest.TestCase):
    def test_materialize_commits_only_the_target_file(self) -> None:
        with TemporaryDirectory() as tmpdir:
            repo_dir = Path(tmpdir)
            run_git(repo_dir, "init")
            run_git(repo_dir, "config", "user.name", "Test User")
            run_git(repo_dir, "config", "user.email", "test@example.com")

            unrelated = repo_dir / "unrelated.txt"
            unrelated.write_text("first\n", encoding="utf-8")
            run_git(repo_dir, "add", "unrelated.txt")
            run_git(repo_dir, "commit", "-m", "initial")

            unrelated.write_text("first\nsecond\n", encoding="utf-8")
            run_git(repo_dir, "add", "unrelated.txt")

            materializer = GitMaterializer(repo_dir)
            record = StoredActRecord(
                metadata=make_act(act_number="5", title="Tracked Act"),
                position=1,
                raw_path="data/raw/sl/2026/issue-1/acts/5.json",
            )

            materializer.materialize(record)

            committed_files = run_git(repo_dir, "show", "--name-only", "--pretty=format:", "HEAD").splitlines()
            staged_files = run_git(repo_dir, "diff", "--cached", "--name-only").splitlines()

            self.assertEqual(committed_files, ["acts/sl/2026/issue-1/5.md"])
            self.assertEqual(staged_files, ["unrelated.txt"])


def run_git(repo_dir: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()
