import argparse
import json
import sys
import time
from pathlib import Path

from pipeline.config import CONFIG
from pipeline.universe.models import Metadata  # adjust import path if Metadata lives elsewhere
from pipeline.universe.orchestrator import IngestionOrchestrator  # adjust import path if needed
from pipeline.universe.db_writer import ChecklistDBWriter
from pipeline.compare_counts import print_comparison_report



def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest a raw checklist file into PostgreSQL (marketplace)."
    )
    parser.add_argument("checklist_file", type=Path, help="Path to raw checklist text file")
    parser.add_argument("--card-type", required=True, choices=["Sports", "TCG", "Other"])
    parser.add_argument("--game", required=True, help="Sport or game name (e.g., Baseball, Pokemon)")
    parser.add_argument("--category", required=True, help="Catalog category (e.g., Baseball Cards)")
    parser.add_argument("--year", type=int, default=None, help="Release year (e.g., 2025)")
    parser.add_argument("--manufacturer", default=None, help="Manufacturer (e.g., Topps, Panini)")
    parser.add_argument("--manufacturer-set", default=None, help="Set release name (e.g., Series 1)")
    parser.add_argument("--source", default=None, help="Checklist source URL or label")
    parser.add_argument("--force", action="store_true", help="Bypass content_hash check and re-run LLM")
    parser.add_argument("--dry-run", action="store_true", help="Extract & validate JSON without writing to DB")
    parser.add_argument("--dump-json", type=Path, default=None, help="Optional path to save validated JSON")
    parser.add_argument(
        "--no-audit",
        action="store_true",
        help="Skip printing the post-ingestion Expected vs. JSON vs. DB comparison table",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.checklist_file.is_file():
        print(f"Error: Checklist file not found: {args.checklist_file}", file=sys.stderr)
        return 1

    raw_text = args.checklist_file.read_text(encoding="utf-8")
    source = args.source or str(args.checklist_file)

    metadata = Metadata(
        card_type=args.card_type,
        game=args.game,
        category=args.category,
        year=args.year,
        manufacturer=args.manufacturer,
        manufacturer_set=args.manufacturer_set,
        checklist_source=source,
        ai_model=CONFIG.parse_model,  # verify field name on CONFIG
        ai_version=CONFIG.ai_version,
        ingested_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )

    writer = ChecklistDBWriter()
    content_hash = writer.compute_content_hash(raw_text, metadata.to_dict())
    print(f"Content hash: {content_hash[:16]}...")

    # 1. Fast pre-check before touching Open WebUI / Ollama
    if not args.force and not args.dry_run and writer.is_already_ingested(content_hash):
        print("Already ingested (matching content_hash in checklist_ingestions). Skipping.")
        return 0

    # 2. Run LLM extraction + schema validation
    t0 = time.perf_counter()
    print("Running IngestionOrchestrator...")
    orchestrator = IngestionOrchestrator()
    unified_checklist = orchestrator.run(raw=raw_text, metadata=metadata)
    elapsed = time.perf_counter() - t0
    print(
        f"Extraction finished in {elapsed:.1f}s "
        f"({len(unified_checklist.get('subsets', []))} subsets, "
        f"{len(unified_checklist.get('cards', []))} cards)."
    )

    if args.dump_json:
        args.dump_json.write_text(json.dumps(unified_checklist, indent=2), encoding="utf-8")
        print(f"Saved validated JSON to {args.dump_json}")

    if args.dry_run:
        print("Dry-run enabled; skipping database write.")
        return 0

    # 3. Persist atomically into PostgreSQL
    counts = writer.write_checklist(unified_checklist, content_hash=content_hash)
    if not args.no_audit:
        print()
        print_comparison_report(
            checklist_path=args.checklist_file,
            unified_checklist=unified_checklist,
            manufacturer_set=args.manufacturer_set,
        )

    print(
        f"Persisted to PostgreSQL: "
        f"{counts['sets']} sets, {counts['parallels']} parallels, {counts['cards']} cards."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
