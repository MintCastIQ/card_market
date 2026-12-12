import hashlib
import json
import re
from typing import Any

import psycopg

from pipeline.config import CONFIG

_TRAILING_SERIAL_RE = re.compile(r"\s*/\s*(\d+)\s*$")


class ChecklistDBWriter:
    """
    Immutable, insert-only PostgreSQL persistence for validated UnifiedChecklist payloads.
    Uses content_hash on checklist_ingestions to short-circuit already-ingested checklists.
    """

    def __init__(self, database_url: str = CONFIG.database_url) -> None:
        self.database_url = database_url

    @staticmethod
    def compute_content_hash(raw_text: str, metadata: dict[str, Any]) -> str:
        """Deterministic SHA-256 hash of raw checklist text + release identity fields."""
        identity = {
            "card_type": metadata.get("card_type"),
            "game": metadata.get("game"),
            "year": metadata.get("year"),
            "manufacturer": metadata.get("manufacturer"),
            "manufacturer_set": metadata.get("manufacturer_set"),
            "category": metadata.get("category"),
            "checklist_source": metadata.get("checklist_source"),
            "ai_model": metadata.get("ai_model"),
            "ai_version": metadata.get("ai_version"),
        }
        payload = f"{raw_text}\n{json.dumps(identity, sort_keys=True)}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _clean_parallel_name(name: str, serial_max: int | None) -> str:
        """Strip trailing '/NNN' from parallel_name when serial_max is known."""
        cleaned = name.strip()
        if serial_max is not None:
            match = _TRAILING_SERIAL_RE.search(cleaned)
            if match and int(match.group(1)) == serial_max:
                cleaned = cleaned[: match.start()].strip()
        return cleaned

    def is_already_ingested(self, content_hash: str) -> bool:
        """Return True if this exact checklist + metadata hash is already recorded."""
        with psycopg.connect(self.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                """
                    SELECT 1 FROM public.checklist_ingestions
                    WHERE content_hash = %s
                    LIMIT 1
                    """,
                (content_hash,),
            )
            return cur.fetchone() is not None

    def _get_or_insert_set(
        self,
        cur: psycopg.Cursor[Any],
        metadata: dict[str, Any],
        subset_name: str | None,
    ) -> int:
        card_type = metadata["card_type"]
        game = metadata["game"]
        year = metadata.get("year")
        manufacturer = metadata.get("manufacturer")
        manufacturer_set = metadata.get("manufacturer_set")
        category = metadata["category"]
        checklist_source = metadata["checklist_source"]

        if card_type == "Sports":
            sport = game
            set_name = None
        else:
            sport = None
            parts = [p for p in (manufacturer_set, subset_name) if p]
            set_name = " ".join(parts) if parts else None

        cur.execute(
            """
            SELECT id FROM public.sets
            WHERE card_type = %s
              AND game = %s
              AND COALESCE(year, -1) = COALESCE(%s, -1)
              AND COALESCE(manufacturer, '') = COALESCE(%s, '')
              AND COALESCE(manufacturer_set, '') = COALESCE(%s, '')
              AND COALESCE(subset, '') = COALESCE(%s, '')
              AND COALESCE(set_name, '') = COALESCE(%s, '')
            """,
            (card_type, game, year, manufacturer, manufacturer_set, subset_name, set_name),
        )
        row = cur.fetchone()
        if row:
            return int(row[0])

        cur.execute(
            """
            INSERT INTO public.sets (
                year, manufacturer, manufacturer_set, subset, sport,
                set_name, game, card_type, category, checklist_source
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                year,
                manufacturer,
                manufacturer_set,
                subset_name,
                sport,
                set_name,
                game,
                card_type,
                category,
                checklist_source,
            ),
        )
        inserted = cur.fetchone()
        assert inserted is not None
        return int(inserted[0])

    def _insert_parallels(
        self,
        cur: psycopg.Cursor[Any],
        set_id: int,
        parallels: list[dict[str, Any]],
    ) -> int:
        inserted = 0
        for p in parallels:
            raw_name = str(p["parallel_name"]).strip()
            if not raw_name or raw_name.lower() == "base":
                continue

            serial_max = p.get("serial_max")
            parallel_name = self._clean_parallel_name(raw_name, serial_max)

            cur.execute(
                """
                INSERT INTO public.set_parallels (
                    set_id, parallel_name, serial_numbered, serial_max, print_run, exclusive_to
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (set_id, parallel_name) DO NOTHING
                """,
                (
                    set_id,
                    parallel_name,
                    bool(p.get("serial_numbered", False)),
                    serial_max,
                    p.get("print_run"),
                    p.get("exclusive_to"),
                ),
            )
            inserted += cur.rowcount
        return inserted

    def _insert_cards(
        self,
        cur: psycopg.Cursor[Any],
        subset_to_set_id: dict[str | None, int],
        cards: list[dict[str, Any]],
    ) -> int:
        inserted = 0
        for card in cards:
            subset_name = card.get("subset")
            set_id = subset_to_set_id[subset_name]
            cur.execute(
                """
                INSERT INTO public.cards (
                    set_id, card_number, card_name, team, position,
                    rookie_card, rarity, language
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (set_id, card_number, card_name) DO NOTHING
                """,
                (
                    set_id,
                    str(card["card_number"]),
                    str(card["card_name"]),
                    card.get("team"),
                    card.get("position"),
                    bool(card.get("rookie_card", False)),
                    card.get("rarity"),
                    card.get("language") or "English",
                ),
            )
            inserted += cur.rowcount
        return inserted

    def write_checklist(
        self,
        checklist: dict[str, Any],
        content_hash: str | None = None,
    ) -> dict[str, int]:
        """
        Insert a UnifiedChecklist dict into PostgreSQL inside one atomic transaction.
        Returns inserted row counts: {"sets": ..., "parallels": ..., "cards": ...}.
        """
        metadata = checklist["metadata"]
        subsets = checklist.get("subsets", [])
        cards = checklist.get("cards", [])

        subset_to_set_id: dict[str | None, int] = {}
        total_parallels = 0

        with psycopg.connect(self.database_url) as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    for sub in subsets:
                        s_name = sub.get("subset_name")
                        set_id = self._get_or_insert_set(cur, metadata, s_name)
                        subset_to_set_id[s_name] = set_id
                        total_parallels += self._insert_parallels(
                            cur, set_id, sub.get("parallels") or []
                        )

                    for card in cards:
                        s_name = card.get("subset")
                        if s_name not in subset_to_set_id:
                            subset_to_set_id[s_name] = self._get_or_insert_set(
                                cur, metadata, s_name
                            )

                    total_cards = self._insert_cards(cur, subset_to_set_id, cards)

                    first_set_id = next(iter(subset_to_set_id.values()), None)
                    cur.execute(
                        """
                        INSERT INTO public.checklist_ingestions (
                            set_id, raw_source, ai_model, ai_version, content_hash
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (content_hash) WHERE content_hash IS NOT NULL DO NOTHING
                        """,
                        (
                            first_set_id,
                            metadata["checklist_source"],
                            metadata["ai_model"],
                            metadata.get("ai_version"),
                            content_hash,
                        ),
                    )

        return {
            "sets": len(subset_to_set_id),
            "parallels": total_parallels,
            "cards": total_cards,
        }
