from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

class GazettePart(StrEnum):
    SL = "SL"
    MU = "MU"

    @property
    def eli_segment(self) -> str:
        return {
            GazettePart.SL: "sluzbeni",
            GazettePart.MU: "medunarodni",
        }[self]


@dataclass(frozen=True, slots=True)
class ActIdentifier:
    part: GazettePart
    year: int
    issue_number: int
    act_number: str

    @property
    def eli_path(self) -> str:
        return f"/eli/{self.part.eli_segment}/{self.year}/{self.issue_number}/{self.act_number}"


@dataclass(frozen=True, slots=True)
class ActEmbodiment:
    iri: str
    media_type: str | None = None


class AmendmentKind(StrEnum):
    AMENDMENT = "amendment"
    AMENDMENT_AND_SUPPLEMENT = "amendment_and_supplement"
    SUPPLEMENT = "supplement"
    REPEAL = "repeal"
    CORRECTION = "correction"


class GraphRelationType(StrEnum):
    AMENDS = "amends"
    AMENDED_BY = "amended_by"
    CHANGES = "changes"
    CHANGED_BY = "changed_by"
    CORRECTS = "corrects"
    CORRECTED_BY = "corrected_by"
    REPEALS = "repeals"
    REPEALED_BY = "repealed_by"
    BASED_ON = "based_on"


@dataclass(frozen=True, slots=True)
class AmendmentHint:
    kind: AmendmentKind
    target_title_guess: str | None
    confidence: str = "heuristic"


@dataclass(frozen=True, slots=True)
class AmendmentResolution:
    target_eli: str
    target_title: str
    confidence: str
    method: str


@dataclass(frozen=True, slots=True)
class ActLink:
    source: ActIdentifier
    relation_type: GraphRelationType
    target_eli: str
    target_title: str | None = None
    target_identifier: ActIdentifier | None = None


@dataclass(frozen=True, slots=True)
class ActMetadata:
    identifier: ActIdentifier
    eli: str
    title: str
    document_type_iri: str | None
    passed_by_iri: str | None
    publication_date: str | None
    document_date: str | None
    pdf_url: str | None = None
    amendment_hint: AmendmentHint | None = None
    embodiments: tuple[ActEmbodiment, ...] = ()
    raw_jsonld: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    @property
    def canonical_url(self) -> str | None:
        from nn_ingest.domain.normalization import derive_canonical_url

        return derive_canonical_url(self.pdf_url, self.embodiments)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["identifier"]["part"] = self.identifier.part.value
        payload["canonical_url"] = self.canonical_url
        return payload


@dataclass(frozen=True, slots=True)
class Issue:
    part: GazettePart
    year: int
    number: int
    act_numbers: tuple[str, ...]
    acts: tuple[ActMetadata, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "part": self.part.value,
            "year": self.year,
            "number": self.number,
            "act_numbers": list(self.act_numbers),
            "acts": [act.to_dict() for act in self.acts],
        }


@dataclass(frozen=True, slots=True)
class StoredActRecord:
    metadata: ActMetadata
    position: int
    raw_path: str | None = None
    git_commit_sha: str | None = None
    git_materialized_at: str | None = None
    amendment_resolution: AmendmentResolution | None = None
