import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from pipeline.compare_counts import print_comparison_report
from pipeline.config import CONFIG
from pipeline.loaders.xlsx_loader import SpreadsheetChecklistLoader
from pipeline.universe.db_writer import ChecklistDBWriter
from pipeline.universe.hybrid_orchestrator import HybridOrchestrator
from pipeline.universe.models import Metadata
from pipeline.dry_run_report import print_dry_run_summary

_SPREADSHEET_EXTS = {".xlsx", ".xlsm", ".csv"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest a checklist file (.xlsx, .csv, or .txt) into PostgreSQL (staging -> public)."
    )
    parser.add_argument("checklist_file", type=Path, help="Path to checklist file (.xlsx, .csv, or .txt)")
    parser.add_argument("--card-type", required=True, choices=["Sports", "TCG", "Other"])
    parser.add_argument("--game", required=True, help="Sport or game name (e.g., Baseball, Pokemon)")
    parser.add_argument("--category", required=True, help="Catalog category (e.g., Baseball Cards)")
    parser.add_argument("--year", type=int, default=None, help="Release year (e.g., 2025)")
    parser.add_argument("--manufacturer", default=None, help="Manufacturer (e.g., Topps, Panini)")
    parser.add_argument("--manufacturer-set", default=None, help="Set release name (e.g., Series 1)")
    parser.add_argument("--source", default=None, help="Checklist source URL or label")
    parser.add_argument(
        "--subset",
        action="append",
        dest="subsets",
        default=None,
        help="Target specific subset name(s) only (repeatable)",
    )
    parser.add_argument(
        "--repair",
        action="store_true",
        help="Re-extract targeted/selected subsets into staging and additively insert missing rows",
    )
    parser.add_argument(
        "--promote",
        action="store_true",
        help="Promote verified matching release/subsets from staging into public",
    )
    parser.add_argument(
        "--promote-only",
        action="store_true",
        help="Skip extraction and promote already-staged rows directly into public",
    )
    parser.add_argument("--force", action="store_true", help="Alias for --repair across all subsets")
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

    writer = ChecklistDBWriter(schema="staging")
    unified_checklist = None

    if not args.promote_only:
        is_spreadsheet = args.checklist_file.suffix.lower() in _SPREADSHEET_EXTS
        raw_bytes = args.checklist_file.read_bytes()
        # Deterministic text/fingerprint used for per-subset SHA-256 hashing
        raw_fingerprint = (
            hashlib.sha256(raw_bytes).hexdigest()
            if is_spreadsheet
            else raw_bytes.decode("utf-8")
        )
        source = args.source or str(args.checklist_file)
        bypass_hash = args.repair or args.force or args.dry_run

        metadata = Metadata(
            card_type=args.card_type,
            game=args.game,
            category=args.category,
            year=args.year,
            manufacturer=args.manufacturer,
            manufacturer_set=args.manufacturer_set,
            checklist_source=source,
            ai_model="deterministic-xlsx" if is_spreadsheet else CONFIG.expert_model,
            ai_version=CONFIG.ai_version,
            ingested_at=datetime.now(timezone.utc).isoformat(),
        )
        meta_dict = metadata.to_dict()

        def should_skip(subset_name: str) -> bool:
            if bypass_hash:
                return False
            canonical = writer.build_mintcastiq_set_name(meta_dict, subset_name)
            sub_hash = writer.compute_subset_hash(raw_fingerprint, meta_dict, subset_name)
            if writer.is_already_ingested(sub_hash, schema="staging"):
                print(
                    f"  [HashMatch:staging] {canonical} ({sub_hash[:12]}...) already staged.",
                    flush=True,
                )
                return True
            return False

        t0 = time.perf_counter()
        if is_spreadsheet:
            print("Running SpreadsheetChecklistLoader (target=staging)...", flush=True)
            loader = SpreadsheetChecklistLoader()
            unified_checklist = loader.load(
                file_path=args.checklist_file,
                metadata=metadata,
                only_subsets=args.subsets,
            )
            if not bypass_hash:
                filtered_subsets = []
                allowed_sub_names = set()
                for sub_info in unified_checklist.get("subsets", []):
                    s_name = sub_info["subset_name"]
                    if not should_skip(s_name):
                        filtered_subsets.append(sub_info)
                        allowed_sub_names.add(s_name)
                unified_checklist["subsets"] = filtered_subsets
                unified_checklist["cards"] = [
                    c
                    for c in unified_checklist.get("cards", [])
                    if c.get("subset") in allowed_sub_names
                ]
        else:
            print("Running HybridOrchestrator (target=staging)...", flush=True)
            orchestrator = HybridOrchestrator()
            unified_checklist = orchestrator.run(
                raw=raw_fingerprint,
                metadata=metadata,
                only_subsets=args.subsets,
                should_skip_subset=should_skip,
            )

        elapsed = time.perf_counter() - t0
        print(
            f"Extraction finished in {elapsed:.2f}s "
            f"({len(unified_checklist.get('subsets', []))} subsets, "
            f"{len(unified_checklist.get('cards', []))} cards).",
            flush=True,
        )

        if args.dump_json:
            args.dump_json.write_text(
                json.dumps(unified_checklist, indent=2), encoding="utf-8"
            )
            print(f"Saved validated JSON to {args.dump_json}", flush=True)

        if args.dry_run:
            print_dry_run_summary(unified_checklist)
            print("\nDry-run enabled; skipping database write.")
            return 0


        counts = writer.write_checklist(
            unified_checklist, raw_text=raw_fingerprint, schema="staging"
        )
        print(
            f"Persisted to staging: "
            f"{counts['sets']} sets, {counts['parallels']} parallels, {counts['cards']} cards, "
            f"{counts.get('teams', 0)} teams, {counts.get('players', 0)} players.",
            flush=True,
        )

    if args.promote or args.promote_only:
        target_subsets = args.subsets or [None]
        tot_sets = tot_par = tot_cards = 0
        for sub in target_subsets:
            promoted = writer.promote_to_public(
                year=args.year,
                manufacturer=args.manufacturer,
                manufacturer_set=args.manufacturer_set,
                subset=sub,
            )
            tot_sets += promoted["sets"]
            tot_par += promoted["parallels"]
            tot_cards += promoted["cards"]
        print(
            f"Promoted staging -> public: "
            f"{tot_sets} sets, {tot_par} parallels, {tot_cards} cards.",
            flush=True,
        )

    if not args.no_audit:
        audit_schema = "public" if (args.promote or args.promote_only) else "staging"
        print()
        print_comparison_report(
            checklist_path=args.checklist_file,
            unified_checklist=unified_checklist,
            manufacturer_set=args.manufacturer_set,
            schema=audit_schema,
            year=args.year,
            manufacturer=args.manufacturer,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

