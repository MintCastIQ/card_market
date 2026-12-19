import argparse
from pathlib import Path

from pipeline.db.connection import DatabaseConnectionManager, validate_schema
from pipeline.db.entity_resolver import EntityResolver
from pipeline.db.queries import insert_card_team_sql

DEFAULT_SEED_SQL = Path("schemas/db/seeds/seed_baseball_teams.sql")

def backfill_unresolved_teams(
    schema: str = "staging",
    seed_sql: Path | None = DEFAULT_SEED_SQL,
) -> dict[str, int]:
    target = validate_schema(schema)
    db = DatabaseConnectionManager()
    resolver = EntityResolver(allow_new_teams=False)
    cards_updated = 0
    links_inserted = 0

    with db.connection() as conn:
        with conn.cursor() as cur:
            if seed_sql is not None and seed_sql.is_file():
                cur.execute(seed_sql.read_text(encoding="utf-8"))

            cur.execute(
                f"""
                SELECT c.id, s.sport, c.team
                FROM {target}.cards c
                JOIN {target}.sets s ON s.id = c.set_id
                WHERE s.card_type = 'Sports'
                  AND c.team IS NOT NULL
                  AND TRIM(c.team) <> ''
                  AND (
                      (POSITION('/' IN c.team) = 0 AND c.team_id IS NULL)
                      OR (
                          POSITION('/' IN c.team) > 0
                          AND NOT EXISTS (
                              SELECT 1 FROM {target}.card_teams ct
                              WHERE ct.card_id = c.id
                          )
                      )
                  )
                ORDER BY c.id
                """
            )
            pending = cur.fetchall()

            for card_id, sport, raw_team in pending:
                primary_team_id, all_team_ids = resolver.resolve_card_teams(
                    cur, target, sport, raw_team
                )
                if primary_team_id is not None:
                    cur.execute(
                        f"UPDATE {target}.cards SET team_id = %s WHERE id = %s",
                        (primary_team_id, card_id),
                    )
                    cards_updated += cur.rowcount

                for slot_idx, tid in enumerate(all_team_ids, start=1):
                    cur.execute(
                        insert_card_team_sql(target),
                        (card_id, tid, slot_idx),
                    )
                    links_inserted += cur.rowcount

        conn.commit()

    resolver.log_unresolved_teams(target)
    return {
        "scanned": len(pending),
        "cards_updated": cards_updated,
        "links_inserted": links_inserted,
    }

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Apply team seed SQL and backfill unlinked team_id / card_teams rows."
    )
    parser.add_argument(
        "--schema",
        default="staging",
        choices=["staging", "public"],
        help="Target database schema to backfill (default: staging)",
    )
    parser.add_argument(
        "--seed-file",
        type=Path,
        default=DEFAULT_SEED_SQL,
        help="Path to idempotent SQL seed file (default: schemas/db/seeds/seed_baseball_teams.sql)",
    )
    parser.add_argument(
        "--skip-seed",
        action="store_true",
        help="Skip executing the SQL seed file and only backfill unlinked rows",
    )
    args = parser.parse_args()

    seed_path = None if args.skip_seed else args.seed_file
    stats = backfill_unresolved_teams(schema=args.schema, seed_sql=seed_path)
    print(f"[{args.schema}] Team backfill complete: {stats}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
