from __future__ import annotations

import re
import unicodedata

_LEADING_FORM_MAP = {
    "zakona": "zakon",
    "zakonu": "zakon",
    "uredbe": "uredba",
    "uredbi": "uredba",
    "odluke": "odluka",
    "odluci": "odluka",
    "pravilnika": "pravilnik",
    "pravilniku": "pravilnik",
    "rješenja": "rješenje",
    "rješenju": "rješenje",
    "ispravka": "ispravak",
    "kolektivnog": "kolektivni",
}


def normalize_title(value: str | None) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", value).casefold()
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"\s+", " ", text).strip()
    text = _normalize_leading_word(text)
    text = re.sub(r"[\"'.,;:!?()\[\]{}]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def title_similarity_score(left: str | None, right: str | None) -> float:
    a = normalize_title(left)
    b = normalize_title(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        shorter = min(len(a), len(b))
        longer = max(len(a), len(b))
        return shorter / longer
    left_words = set(a.split())
    right_words = set(b.split())
    if not left_words or not right_words:
        return 0.0
    overlap = len(left_words & right_words)
    union = len(left_words | right_words)
    return overlap / union


def _normalize_leading_word(text: str) -> str:
    parts = text.split(" ", 1)
    head = _LEADING_FORM_MAP.get(parts[0], parts[0])
    if len(parts) == 1:
        return head
    return f"{head} {parts[1]}"
