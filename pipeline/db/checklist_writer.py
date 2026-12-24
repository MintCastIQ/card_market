import hashlib
import json
from typing import Any

import psycopg

from pipeline.config import CONFIG
from pipeline.db.connection import DatabaseConnectionManager, validate_schema
from pipeline.db.entity_resolver import EntityResolver
from pipeline.db.promoter import StagingPromoter
from pipeline.db.queries import (
    insert_card_player_sql,
    insert_card_team_sql,
    insert_ingestion_sql,
    insert_set_sql,
    select_set_sql,
    upsert_card_parallel_sql,
    upsert_card_sql,
    upsert_parallel_sql,
)
from pipeline.db.text_normalizer import (
    split_entity_names,
    strip_checklist_suffix,
    to_display_title_case,
)


class ChecklistDBWriter:
    """Persists a validated UnifiedChecklist payload into staging and promotes to public."""

    def __init__(
        self,
        database_url: str = CONFIG.database_url,
        schema: str = "staging",
        db_manager: DatabaseConnectionManager | None = None,
    ) -> None:
        self.schema = validate_schema(schema)
        self.db = db_manager or DatabaseConnectionManager(database_url=database_url)
        self.database_url = self.db.database_url

    @staticmethod
    def build_mintcastiq_set_name(
        metadata: dict[str, Any], subset_name: str | None
    ) -> str:
        clean_sub = to_display_title_case(strip_checklist_suffix(subset_name))
        parts = [
            str(p)
            for p in (
                metadata.get("year"),
                metadata.get("manufacturer"),
                metadata.get("manufacturer_set"),
                clean_sub,
            )
            if p
        ]
        sport_or_game = metadata.get("game") or ""
        return f"{' '.join(parts)} ({sport_or_game})"


    @classmethod
    def compute_subset_hash(
        cls, raw_text: str, metadata: dict[str, Any], subset_name: str | None
    ) -> str:
        canonical_name = cls.build_mintcastiq_set_name(metadata, subset_name)
        identity = {
            "mintcastiq_set_name": canonical_name,
            "card_type": metadata.get("card_type"),
            "game": metadata.get("game"),
            "year": metadata.get("year"),
            "manufacturer": metadata.get("manufacturer"),
            "manufacturer_set": metadata.get("manufacturer_set"),
            "category": metadata.get("category"),
            "ai_model": metadata.get("ai_model"),
            "ai_version": metadata.get("ai_version"),
        }
        payload = f"{raw_text}\n{json.dumps(identity, sort_keys=True)}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def compute_content_hash(raw_text: str, metadata: dict[str, Any]) -> str:
        identity = {
            "card_type": metadata.get("card_type"),
            "game": metadata.get("game"),
            "year": metadata.get("year"),
            "manufacturer": metadata.get("manufacturer"),
            "manufacturer_set": metadata.get("manufacturer_set"),
            "category": metadata.get("category"),
            "ai_model": metadata.get("ai_model"),
            "ai_version": metadata.get("ai_version"),
        }
        payload = f"{raw_text}\n{json.dumps(identity, sort_keys=True)}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def is_already_ingested(
        self, content_hash: str, schema: str | None = None
    ) -> bool:
        target = validate_schema(schema or self.schema)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT 1 FROM {target}.checklist_ingestions WHERE content_hash = %s LIMIT 1",
                    (content_hash,),
                )
                return cur.fetchone() is not None

    @staticmethod
    def get_or_insert_set(
        cur: psycopg.Cursor[Any],
        schema: str,
        metadata: dict[str, Any],
        subset_name: str | None,
    ) -> int:
        card_type = metadata["card_type"]
        game = metadata["game"]
        year = metadata.get("year")
        manufacturer = metadata.get("manufacturer")
        manufacturer_set = metadata.get("manufacturer_set")
        sport = game if card_type == "Sports" else None

        cur.execute(
            select_set_sql(schema),
            (card_type, game, year, manufacturer, manufacturer_set, subset_name),
        )
        row = cur.fetchone()
        if row:
            return int(row[0])

        display_subset = to_display_title_case(subset_name)
        cur.execute(
            insert_set_sql(schema),
            (
                year,
                manufacturer,
                manufacturer_set,
                display_subset,
                sport,
                game,
                card_type,
                metadata["category"],
                metadata.get("checklist_source"),
            ),
        )

        inserted = cur.fetchone()
        assert inserted is not None
        return int(inserted[0])

    def write_checklist(
        self,
        unified: dict[str, Any],
        content_hash: str | None = None,
        raw_text: str | None = None,
        schema: str | None = None,
    ) -> dict[str, int]:
        target = validate_schema(schema or self.schema)
        metadata = unified["metadata"]
        subsets = unified.get("subsets", [])
        cards = unified.get("cards", [])
        sport = metadata["game"]
        is_sports = metadata.get("card_type") == "Sports"

        set_ids_by_subset: dict[str | None, int] = {}
        pending_card_parallels: list[tuple[int, list[dict[str, Any]]]] = []
        card_ids_by_num: dict[tuple[int, str], list[int]] = {}
        resolver = EntityResolver()
        parallels_upserted = 0
        cards_inserted = 0

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                for sub_obj in subsets:
                    sub_name = sub_obj.get("subset_name")
                    set_id = self.get_or_insert_set(cur, target, metadata, sub_name)
                    set_ids_by_subset[sub_name] = set_id

                    for p in sub_obj.get("parallels", []):
                        has_explicit = bool(p.get("has_explicit_card_parallels", False))
                        cur.execute(
                            upsert_parallel_sql(target),
                            (
                                set_id,
                                to_display_title_case(p["parallel_name"]) or p["parallel_name"],
                                bool(p.get("serial_numbered", False)),
                                p.get("serial_max"),
                                p.get("print_run"),
                                p.get("exclusive_to"),
                                has_explicit,
                            ),
                        )

                        p_row = cur.fetchone()
                        assert p_row is not None
                        parallels_upserted += 1
                        entries = p.get("card_entries") or []
                        if has_explicit and entries:
                            pending_card_parallels.append((int(p_row[0]), entries))

                for card in cards:
                    sub_name = card.get("subset")
                    if sub_name not in set_ids_by_subset:
                        set_ids_by_subset[sub_name] = self.get_or_insert_set(
                            cur, target, metadata, sub_name
                        )
                    set_id = set_ids_by_subset[sub_name]

                    raw_team = card.get("team")
                    clean_team = (
                        " / ".join(split_entity_names(raw_team))
                        if raw_team and raw_team.strip()
                        else None
                    )
                    clean_card = (
                        " / ".join(split_entity_names(card["card_name"]))
                        if is_sports
                        else card["card_name"]
                    )
                    raw_pos = card.get("position")

                    if is_sports:
                        primary_team_id, all_team_ids = resolver.resolve_card_teams(
                            cur, target, sport, raw_team
                        )
                    else:
                        primary_team_id, all_team_ids = None, []

                    c_num_str = str(card["card_number"])
                    cur.execute(
                        upsert_card_sql(target),
                        (
                            set_id,
                            c_num_str,
                            clean_card,
                            clean_team,
                            primary_team_id,
                            raw_pos,
                            bool(card.get("rookie_card", False)),
                            card.get("language") or "English",
                        ),
                    )
                    card_row = cur.fetchone()
                    assert card_row is not None
                    card_id, was_inserted = int(card_row[0]), bool(card_row[1])
                    card_ids_by_num.setdefault((set_id, c_num_str), []).append(card_id)
                    if was_inserted:
                        cards_inserted += 1

                    if is_sports:
                        for slot_idx, tid in enumerate(all_team_ids, start=1):
                            cur.execute(
                                insert_card_team_sql(target),
                                (card_id, tid, slot_idx),
                            )
                        for slot_idx, p_name in enumerate(
                            split_entity_names(clean_card), start=1
                        ):
                            player_id, needs_review = resolver.resolve_player(
                                cur,
                                target,
                                sport,
                                p_name,
                                team_id=primary_team_id,
                                position=raw_pos,
                            )
                            if player_id is not None:
                                cur.execute(
                                    insert_card_player_sql(target),
                                    (card_id, player_id, slot_idx, needs_review),
                                )

                if pending_card_parallels:
                    cur.execute(
                        f"SELECT id, set_id, card_number FROM {target}.cards WHERE set_id = ANY(%s)",
                        (list(set_ids_by_subset.values()),),
                    )
                    for db_cid, db_sid, db_cnum in cur.fetchall():
                        bucket = card_ids_by_num.setdefault(
                            (int(db_sid), str(db_cnum)), []
                        )
                        if int(db_cid) not in bucket:
                            bucket.append(int(db_cid))

                    cur.execute(
                        f"SELECT id, set_id FROM {target}.set_parallels WHERE id = ANY(%s)",
                        ([p_id for p_id, _ in pending_card_parallels],),
                    )
                    par_set_lookup = {
                        int(pid): int(sid) for pid, sid in cur.fetchall()
                    }
                    for parallel_id, entries in pending_card_parallels:
                        sid = par_set_lookup[parallel_id]
                        for entry in entries:
                            c_num = str(entry["card_number"])
                            s_max = entry.get("serial_max")
                            for cid in card_ids_by_num.get((sid, c_num), []):
                                cur.execute(
                                    upsert_card_parallel_sql(target),
                                    (cid, parallel_id, s_max),
                                )

                raw_source = metadata.get("checklist_source") or "unknown"
                if raw_text is not None and set_ids_by_subset:
                    for sub_name, set_id in set_ids_by_subset.items():
                        sub_hash = self.compute_subset_hash(raw_text, metadata, sub_name)
                        canonical_name = self.build_mintcastiq_set_name(metadata, sub_name)
                        cur.execute(
                            insert_ingestion_sql(target),
                            (
                                set_id,
                                raw_source,
                                sub_hash,
                                metadata.get("ai_model") or "unknown",
                                metadata.get("ai_version"),
                                canonical_name,
                            ),
                        )
                elif content_hash and set_ids_by_subset:
                    primary_sub_name, primary_set_id = next(iter(set_ids_by_subset.items()))
                    cur.execute(
                        insert_ingestion_sql(target),
                        (
                            primary_set_id,
                            raw_source,
                            content_hash,
                            metadata.get("ai_model") or "unknown",
                            metadata.get("ai_version"),
                            self.build_mintcastiq_set_name(metadata, primary_sub_name),
                        ),
                    )

            conn.commit()
            resolver.log_unresolved_teams(target)

        return {
            "sets": len(set_ids_by_subset),
            "parallels": parallels_upserted,
            "cards": cards_inserted,
            "teams": resolver.unique_team_count,
            "players": resolver.unique_player_count,
        }

    def promote_to_public(
        self,
        year: int | None = None,
        manufacturer: str | None = None,
        manufacturer_set: str | None = None,
        subset: str | None = None,
    ) -> dict[str, int]:
        promoter = StagingPromoter(
            db_manager=self.db,
            set_resolver=self.get_or_insert_set,
        )
        return promoter.promote_to_public(
            year=year,
            manufacturer=manufacturer,
            manufacturer_set=manufacturer_set,
            subset=subset,
        )