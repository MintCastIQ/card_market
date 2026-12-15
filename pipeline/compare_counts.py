import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import psycopg

from pipeline.config import CONFIG

_CARD_COUNT_RE = re.compile(r"^(\d+)\s+cards?\.?$", re.IGNORECASE)
_ALLOWED_SCHEMAS = {"staging", "public"}


def parse_expected_counts(checklist_path: Path) -> list[tuple[str, int]]:
    lines = [
        line.strip()
        for line in checklist_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    expected: list[tuple[str, int]] = []
    for i, line in enumerate(lines):
        m = _CARD_COUNT_RE.match(line)
        if m and i > 0:
            expected.append((lines[i - 1], int(m.group(1))))
    return expected


def load_json_counts(json_path: Path) -> Counter[str]:
    if not json_path.is_file():
        return Counter()
    data = json.loads(json_path.read_text(encoding="utf-8"))
    return Counter(c.get("subset") or "<None>" for c in data.get("cards", []))


def load_db_counts(
    database_url: str,
    manufacturer_set: str | None = None,
    schema: str = "staging",
) -> dict[str, tuple[int, int]]:
    if schema not in _ALLOWED_SCHEMAS:
        raise ValueError(f"Unsupported schema: {schema!r}")
    query = f"""
        SELECT s.id, COALESCE(s.subset, s.set_name, '<None>') AS subset_name, COUNT(c.id) AS card_count
        FROM {schema}.v_sets s
        LEFT JOIN {schema}.cards c ON c.set_id = s.id
        WHERE (%s::text IS NULL OR s.manufacturer_set = %s::text)
        GROUP BY s.id, subset_name
        ORDER BY s.id
    """
    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (manufacturer_set, manufacturer_set))
            return {row[1]: (int(row[0]), int(row[2])) for row in cur.fetchall()}


def print_comparison_report(
    checklist_path: Path,
    unified_checklist: dict[str, Any] | None = None,
    json_path: Path | None = None,
    manufacturer_set: str | None = None,
    database_url: str = CONFIG.database_url,
    schema: str = "staging",
) -> None:
    expected_list = parse_expected_counts(checklist_path)
    expected_map = dict(expected_list)

    if unified_checklist is not None:
        json_counts = Counter(
            c.get("subset") or "<None>" for c in unified_checklist.get("cards", [])
        )
    elif json_path is not None:
        json_counts = load_json_counts(json_path)
    else:
        json_counts = Counter()

    db_counts = load_db_counts(database_url, manufacturer_set, schema=schema)

    ordered_subsets = [name for name, _ in expected_list]
    seen = set(ordered_subsets)
    for extra in list(json_counts.keys()) + list(db_counts.keys()):
        if extra not in seen:
            ordered_subsets.append(extra)
            seen.add(extra)

    db_col = f"DB({schema[:3]})"
    header = (
        f"{'ID':>4}  {'Subset':<58} {'Expected':>8} {'JSON':>8} {db_col:>8} {'Delta':>8}"
    )
    print(header)
    print("-" * len(header))

    exact_matches = 0
    total_exp = total_json = total_db = 0

    for sub in ordered_subsets:
        exp = expected_map.get(sub, 0)
        jsn = json_counts.get(sub, 0)
        set_id, db = db_counts.get(sub, (0, 0))
        delta = db - exp

        total_exp += exp
        total_json += jsn
        total_db += db
        if exp > 0 and delta == 0:
            exact_matches += 1

        id_str = str(set_id) if set_id else "-"
        delta_str = f"{delta:+d}" if delta != 0 else "0"
        print(f"{id_str:>4}  {sub:<58} {exp:>8} {jsn:>8} {db:>8} {delta_str:>8}")

    print("-" * len(header))
    print(
        f"{'':>4}  {'TOTAL':<58} {total_exp:>8} {total_json:>8} {total_db:>8} {total_db - total_exp:+8d}"
    )
    print(
        f"\n[{schema}] Exact matches (delta == 0): {exact_matches} / {len(expected_list)} expected subsets"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare Checklist vs. JSON vs. DB subset card counts."
    )
    parser.add_argument("checklist_file", type=Path, help="Path to raw checklist text file")
    parser.add_argument(
        "--json-file", type=Path, default=Path("/tmp/last_ingested.json")
    )
    parser.add_argument(
        "--manufacturer-set", default=None, help="Optional filter on sets.manufacturer_set"
    )
    parser.add_argument(
        "--schema",
        default="staging",
        choices=["staging", "public"],
        help="Target DB schema to audit (default: staging)",
    )
    args = parser.parse_args()

    print_comparison_report(
        checklist_path=args.checklist_file,
        json_path=args.json_file,
        manufacturer_set=args.manufacturer_set,
        schema=args.schema,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


