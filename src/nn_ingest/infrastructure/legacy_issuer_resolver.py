from __future__ import annotations

import csv
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


SABOR_IRI = "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19505"
PRESIDENT_IRI = "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19548"
PRESIDENT_FEMALE_IRI = "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/21555"
GOVERNMENT_IRI = "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19560"
NATIONAL_BANK_IRI = "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19957"

HISTORICAL_ISSUER_ALIASES = {
    "Sabor Republike Hrvatske": SABOR_IRI,
    "SABOR SR HRVATSKE": SABOR_IRI,
    "ZASTUPNIČKI DOM SABORA REPUBLIKE HRVATSKE": SABOR_IRI,
    "ZASTUPNIČKI DOM HRVATSKOGA SABORA": SABOR_IRI,
    "ZASTUPNIČKI DOM HRVATSKOGA DRŽAVNOG SABORA": SABOR_IRI,
    "ŽUPANIJSKI DOM HRVATSKOGA SABORA": SABOR_IRI,
    "ŽUPANIJSKI DOM HRVATSKOGA DRŽAVNOG SABORA": SABOR_IRI,
    "PREDSJEDNIK REPUBLIKE HRVATSKE": PRESIDENT_IRI,
    "PREDSJEDNICA REPUBLIKE HRVATSKE": PRESIDENT_FEMALE_IRI,
    "Vlada Republike Hrvatske": GOVERNMENT_IRI,
    "NARODNA BANKA HRVATSKE": NATIONAL_BANK_IRI,
    "KOMISIJA ZA VRIJEDNOSNE PAPIRE REPUBLIKE HRVATSKE": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19956",
    "MINISTARSTVO POLJOPRIVREDE, RIBARSTVA I RURALNOG RAZVOJA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19656",
    "MINISTARSTVO POLJOPRIVREDE I ŠUMARSTVA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19656",
    "MINISTARSTVO POLJOPRIVREDE, ŠUMARSTVA I VODNOGA GOSPODARSTVA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19656",
    "MINISTARSTVO  POLJOPRIVREDE, ŠUMARSTVA I VODNOGA GOSPODARSTVA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19656",
    "Ministarstvo zdravstva i socijalne skrbi": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/21402",
    "MINISTARSTVO POMORSTVA, PROMETA I VEZA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19670",
    "HRVATSKA AGENCIJA ZA POŠTU I ELEKTRONIČKE KOMUNIKACIJE": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/20241",
    "IZBORNO POVJERENSTVO REPUBLIKE HRVATSKE": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/21308",
    "RF MIROVINSKOG I INVALIDSKOG OSIGURANJA RADNIKA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/20086",
    "RF MIROVINSKOG I INVALIDSKOG OSIGURANJA SAMOSTALNIH PRIVREDNIKA HRVATSKE": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/20086",
    "REPUBLIČKI FOND MIROVINSKOG I INVALIDSKOG OSIGURANJA INDIVIDUALNIH POLJOPRIVREDNIKA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/20086",
    "Republički fond zdravstvenog osiguranja i zdravstva Hrvatske": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/20088",
    "DRŽAVNI ZAVOD ZA NORMIZACIJU I MJERITELJSTVO": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/19874",
    "MINISTARSTVO ZNANOSTI, OBRAZOVANJA I ŠPORTA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/21986",
    "MINISTARSTVO PROSVJETE I ŠPORTA": "https://narodne-novine.nn.hr/eli/vocabularies/nn-institutions/21986",
}


@dataclass(frozen=True, slots=True)
class LegacyIssuerBackfillStats:
    scanned: int
    updated: int
    unresolved: int
    skipped_with_existing_iri: int
    skipped_no_issuer: int


class LegacyIssuerResolver:
    def __init__(
        self,
        *,
        exact_map: dict[str, str],
        folded_unique_map: dict[str, str],
        alias_map: dict[str, str] | None = None,
    ) -> None:
        self._exact_map = exact_map
        self._folded_unique_map = folded_unique_map
        self._alias_map = alias_map or HISTORICAL_ISSUER_ALIASES

    def resolve(self, issuer: str | None) -> str | None:
        if not issuer:
            return None
        exact_key = normalize_issuer_text(issuer)
        if not exact_key or exact_key == "-":
            return None
        if exact_key in self._exact_map:
            return self._exact_map[exact_key]
        if exact_key in self._alias_map:
            return self._alias_map[exact_key]
        return self._folded_unique_map.get(fold_issuer_text(exact_key))

    @classmethod
    def build_from_local_data(
        cls,
        *,
        db_path: Path,
        index_dir: Path,
        modern_year_start: int = 2015,
        modern_year_end: int = 2026,
    ) -> "LegacyIssuerResolver":
        act_lookup = _load_modern_act_issuer_lookup(db_path=db_path, year_start=modern_year_start, year_end=modern_year_end)
        exact_counts: dict[str, Counter[str]] = defaultdict(Counter)
        folded_counts: dict[str, Counter[str]] = defaultdict(Counter)
        for year in range(modern_year_start, modern_year_end + 1):
            index_path = index_dir / f"{year}.csv"
            if not index_path.exists():
                continue
            for row in iter_year_index_rows(index_path):
                passed_by_iri = act_lookup.get((year, row.issue_number, row.act_number))
                if not passed_by_iri:
                    continue
                exact_key = normalize_issuer_text(row.issuer)
                if not exact_key or exact_key == "-":
                    continue
                exact_counts[exact_key][passed_by_iri] += 1
                folded_counts[fold_issuer_text(exact_key)][passed_by_iri] += 1

        exact_map = {
            issuer: counts.most_common(1)[0][0]
            for issuer, counts in exact_counts.items()
            if len(counts) == 1
        }
        folded_unique_map = {
            issuer: counts.most_common(1)[0][0]
            for issuer, counts in folded_counts.items()
            if len(counts) == 1
        }
        return cls(
            exact_map=exact_map,
            folded_unique_map=folded_unique_map,
        )


@dataclass(frozen=True, slots=True)
class YearIndexRow:
    issue_number: int
    act_number: str
    issuer: str | None


class YearIndexIssuerLookup:
    def __init__(self, *, index_dir: Path) -> None:
        self._index_dir = index_dir
        self._cache: dict[int, dict[tuple[int, str], str | None]] = {}

    def get_issuer(self, *, year: int, issue_number: int, act_number: str) -> str | None:
        year_map = self._cache.get(year)
        if year_map is None:
            year_map = {}
            index_path = self._index_dir / f"{year}.csv"
            if index_path.exists():
                for row in iter_year_index_rows(index_path):
                    year_map[(row.issue_number, row.act_number)] = row.issuer
            self._cache[year] = year_map
        return year_map.get((issue_number, act_number))


def iter_year_index_rows(index_path: Path) -> list[YearIndexRow]:
    rows: list[YearIndexRow] = []
    with index_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            issue_number = parse_issue_number((row.get("Izdanje") or "").strip())
            act_number = normalize_issuer_text((row.get("Broj dokumenta") or "").strip())
            if issue_number is None or not act_number:
                continue
            rows.append(
                YearIndexRow(
                    issue_number=issue_number,
                    act_number=act_number,
                    issuer=normalize_issuer_text((row.get("Donositelj dokumenta") or "").strip()) or None,
                )
            )
    return rows


def parse_issue_number(issue_value: str) -> int | None:
    match = re.search(r"NN\s+(\d+)/\d{4}", issue_value, flags=re.I)
    return int(match.group(1)) if match else None


def normalize_issuer_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def fold_issuer_text(value: str) -> str:
    return normalize_issuer_text(value).upper()


def _load_modern_act_issuer_lookup(
    *,
    db_path: Path,
    year_start: int,
    year_end: int,
) -> dict[tuple[int, int, str], str]:
    with sqlite3.connect(db_path) as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT year, issue_number, act_number, passed_by_iri
            FROM acts
            WHERE year BETWEEN ? AND ?
              AND passed_by_iri IS NOT NULL
              AND passed_by_iri != ''
            """,
            (year_start, year_end),
        )
        return {
            (year, issue_number, act_number): passed_by_iri
            for year, issue_number, act_number, passed_by_iri in cursor.fetchall()
        }
