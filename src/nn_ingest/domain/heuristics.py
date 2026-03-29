from __future__ import annotations

import re

from nn_ingest.domain.models import AmendmentHint, AmendmentKind

_PATTERNS: tuple[tuple[AmendmentKind, re.Pattern[str]], ...] = (
    (
        AmendmentKind.CORRECTION,
        re.compile(r"^Ispravak(?:\s+(?P<target>.+))?$", re.IGNORECASE),
    ),
    (
        AmendmentKind.AMENDMENT_AND_SUPPLEMENT,
        re.compile(r"\bo izmjenama i dopunama\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
    (
        AmendmentKind.AMENDMENT_AND_SUPPLEMENT,
        re.compile(r"\bo izmjeni i dopuni\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
    (
        AmendmentKind.AMENDMENT,
        re.compile(r"\bo izmjenama\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
    (
        AmendmentKind.AMENDMENT,
        re.compile(r"\bo izmjeni\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
    (
        AmendmentKind.SUPPLEMENT,
        re.compile(r"\bo dopuni\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
    (
        AmendmentKind.REPEAL,
        re.compile(r"\bo prestanku važenja\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
    (
        AmendmentKind.REPEAL,
        re.compile(r"\bo ukidanju\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
    (
        AmendmentKind.REPEAL,
        re.compile(r"\bo stavljanju izvan snage\b\s+(?P<target>.+)$", re.IGNORECASE),
    ),
)


def infer_amendment_hint(title: str) -> AmendmentHint | None:
    normalized = " ".join(title.split())
    for kind, pattern in _PATTERNS:
        match = pattern.search(normalized)
        if not match:
            continue
        target_title = match.groupdict().get("target")
        if target_title:
            target_title = target_title.strip(" .")
        return AmendmentHint(
            kind=kind,
            target_title_guess=target_title or None,
        )
    return None
