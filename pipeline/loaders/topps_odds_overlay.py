import argparse
import re
import subprocess
from pathlib import Path
from typing import Any

from pipeline.config import CONFIG
from pipeline.db.connection import DatabaseConnectionManager, validate_schema
from pipeline.db.queries import upsert_parallel_sql
from pipeline.db.text_normalizer import to_display_title_case

_ROW_RE = re.compile(
    r"^(?P<desc>.+?)\s{2,}(?P<num>\d+|VARIOUS)?\s*"
    r"(?P<odds>(?:\d[\d,]*:\d[\d,]*|\-)(?:\s+(?:\d[\d,]*:\d[\d,]*|\-))+)\s*$"
)
_LEADING_CARD_WORD_RE = re.compile(r"^cards?\s+", re.IGNORECASE)
_HAS_ODDS_RE = re.compile(r"\d[\d,]*:\d[\d,]*")
_PAGE_NOISE_RE = re.compile(
    r"^(?:component description|page\s+\d+|20\d{2}\s+topps\b|topps$)",
    re.IGNORECASE,
)


def _norm_label(value: str) -> str:
    no_apostrophes = re.sub(r"['’]", "", value.lower())
    return re.sub(r"[^a-z0-9]+", " ", no_apostrophes).strip()


def _candidate_norms(norm_desc: str) -> list[str]:
    variants = [norm_desc, f"mini {norm_desc}"]
    expanded = re.sub(r"\ba g\b", "allen and ginter", norm_desc)
    expanded = re.sub(r"\ballen ginter\b", "allen and ginter", expanded)
    if expanded != norm_desc:
        variants.extend([expanded, f"mini {expanded}"])
    return variants


def _clean_parallel_name(raw_remainder: str) -> str:
    cleaned = _LEADING_CARD_WORD_RE.sub("", raw_remainder.strip()).strip(" -–—:,")
    cleaned = re.sub(r"\bx\s*-\s*$", "X-Fractor", cleaned, flags=re.IGNORECASE)
    return to_display_title_case(cleaned) or ""


def extract_odds_rows(pdf_path: Path) -> list[dict[str, Any]]:
    raw = subprocess.check_output(
        ["pdftotext", "-layout", str(pdf_path), "-"],
        text=True,
    )
    seen: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    pending_prefix: list[str] = []

    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or _PAGE_NOISE_RE.match(stripped):
            pending_prefix.clear()
            continue

        match = _ROW_RE.match(stripped)
        if match:
            desc_parts = pending_prefix + [match.group("desc").strip()]
            pending_prefix.clear()
            desc = re.sub(r"\s+", " ", " ".join(desc_parts)).strip()
            num_tok = (match.group("num") or "").strip().upper()
            serial_max = int(num_tok) if num_tok.isdigit() else None
            serial_numbered = serial_max is not None or num_tok == "VARIOUS"
            rec = {
                "description": desc,
                "serial_numbered": serial_numbered,
                "serial_max": serial_max,
                "print_run": serial_max,
            }
            records.append(rec)
            continue

        if not _HAS_ODDS_RE.search(stripped):
            # If line 1 of a wrapped cell already matched on the previous line
            # (e.g. ending with '-' like 'X-'), append directly to that row.
            if records and (
                records[-1]["description"].endswith("-")
                or stripped.startswith("-")
            ):
                joined = f"{records[-1]['description']}{stripped}"
                records[-1]["description"] = re.sub(r"\s+", " ", joined).strip()
            else:
                pending_prefix.append(stripped)

    for rec in records:
        desc = rec["description"]
        if desc not in seen:
            seen[desc] = rec
    return list(seen.values())


def _load_prefix_map(
    cur: Any,
    target: str,
    year: int,
    manufacturer: str,
    manufacturer_set: str,
) -> dict[str, int]:
    prefix_map: dict[str, int] = {}
    cur.execute(
        f"SELECT id, COALESCE(subset, '') FROM {target}.sets "
        "WHERE year = %s AND manufacturer = %s AND manufacturer_set = %s",
        (year, manufacturer, manufacturer_set),
    )
    for sid, sub in cur.fetchall():
        norm_sub = _norm_label(sub)
        if norm_sub:
            prefix_map[norm_sub] = int(sid)
            alt_sub = re.sub(r"\ballen ginter\b", "allen and ginter", norm_sub)
            prefix_map[alt_sub] = int(sid)

    cur.execute(
        f"SELECT alias_normalized, set_id FROM {target}.set_aliases "
        "WHERE manufacturer = %s "
        "AND (manufacturer_set IS NULL OR manufacturer_set = %s) "
        "AND (year IS NULL OR year = %s)",
        (manufacturer, manufacturer_set, year),
    )
    for alias_norm, set_id in cur.fetchall():
        norm_alias = _norm_label(alias_norm)
        if norm_alias:
            prefix_map[norm_alias] = int(set_id)

    return prefix_map


def apply_topps_odds_pdf(
    pdf_path: Path,
    year: int,
    manufacturer: str,
    manufacturer_set: str,
    schema: str = "staging",
    database_url: str = CONFIG.database_url,
) -> dict[str, Any]:
    target = validate_schema(schema)
    rows = extract_odds_rows(pdf_path)
    db = DatabaseConnectionManager(database_url=database_url)
    upserted = 0
    unmatched: list[str] = []

    with db.connection() as conn:
        with conn.cursor() as cur:
            prefix_map = _load_prefix_map(
                cur, target, year, manufacturer, manufacturer_set
            )
            ordered_prefixes = sorted(prefix_map.keys(), key=len, reverse=True)

            for item in rows:
                norm_desc = _norm_label(item["description"])
                candidates = _candidate_norms(norm_desc)
                if any(c in prefix_map for c in candidates):
                    continue
                matched_pair = next(
                    (
                        (cand, p)
                        for cand in candidates
                        for p in ordered_prefixes
                        if cand.startswith(p + " ")
                    ),
                    None,
                )
                if matched_pair is None:
                    unmatched.append(item["description"])
                    continue
                matched_cand, matched_prefix = matched_pair
                par_name = _clean_parallel_name(matched_cand[len(matched_prefix) :])
                if not par_name:
                    continue
                cur.execute(
                    upsert_parallel_sql(target),
                    (
                        prefix_map[matched_prefix],
                        par_name,
                        item["serial_numbered"],
                        item["serial_max"],
                        item["print_run"],
                        None,
                        False,
                    ),
                )
                upserted += 1
        conn.commit()

    return {"upserted": upserted, "unmatched": unmatched}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Attach set-level parallels from an official Topps pack-odds PDF."
    )
    parser.add_argument("odds_pdf", type=Path, help="Path to Topps pack-odds PDF")
    parser.add_argument("--year", type=int, required=True, help="Release year")
    parser.add_argument("--manufacturer", required=True, help="Manufacturer name")
    parser.add_argument("--manufacturer-set", required=True, help="Set release name")
    parser.add_argument("--schema", default="staging", choices=["staging", "public"])
    args = parser.parse_args()

    res = apply_topps_odds_pdf(
        pdf_path=args.odds_pdf,
        year=args.year,
        manufacturer=args.manufacturer,
        manufacturer_set=args.manufacturer_set,
        schema=args.schema,
    )
    print(f"[{args.schema}] Topps odds parallels upserted: {res['upserted']}", flush=True)
    if res["unmatched"]:
        print(f"[{args.schema}] Unmatched rows ({len(res['unmatched'])}):", flush=True)
        for line in res["unmatched"]:
            print(f"  - {line}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
