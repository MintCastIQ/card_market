import hashlib
import json
import re
import unicodedata
from typing import Any

import psycopg

from pipeline.config import CONFIG

_TRAILING_CHECKLIST_RE = re.compile(r"\s+checklist\s*$", re.IGNORECASE)
_ALLOWED_SCHEMAS = {"staging", "public"}
_MULTI_PLAYER_SPLIT_RE = re.compile(r"\s*/\s*")


def _normalize_entity_name(value: str) -> str:
    """Accent-fold and lowercase a player or team name for deduplication."""
    nfkd = unicodedata.normalize("NFKD", value.strip())
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_str).strip().lower()


def _split_player_names(card_name: str) -> list[str]:
    """Split multi-player card subjects like 'Paul Skenes / Dylan Crews' into individual names."""
    parts = [p.strip() for p in _MULTI_PLAYER_SPLIT_RE.split(card_name) if p.strip()]
    return parts if parts else [card_name.strip()]


class ChecklistDBWriter:
    """
    Persists a validated UnifiedChecklist JSON payload atomically into PostgreSQL
    (defaulting to `staging`, with transactional `promote_to_public()`), populating
    normalized `teams`, `players`, `card_players`, and alias lookups.
    """

    def __init__(
        self,
        database_url: str = CONFIG.database_url,
        schema: str = "staging",
    ) -> None:
        if not database_url:
            raise ValueError("DATABASE_URL / MARKETPLACE_DB_* is not configured.")
        if schema not in _ALLOWED_SCHEMAS:
            raise ValueError(f"Unsupported target schema: {schema!r}")
        self.database_url = database_url
        self.schema = schema

    @staticmethod
    def build_mintcastiq_set_name(
        metadata: dict[str, Any], subset_name: str | None
    ) -> str:
        clean_sub = (
            _TRAILING_CHECKLIST_RE.sub("", subset_name.strip()).strip()
            if subset_name
            else None
        )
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
        target = schema or self.schema
        if target not in _ALLOWED_SCHEMAS:
            raise ValueError(f"Unsupported schema: {target!r}")
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT 1
                    FROM {target}.checklist_ingestions
                    WHERE content_hash = %s
                    LIMIT 1
                    """,
                    (content_hash,),
                )
                return cur.fetchone() is not None

    @staticmethod
    def _get_or_insert_set(
        cur: psycopg.Cursor[Any],
        schema: str,
        metadata: dict[str, Any],
        subset_name: str | None,
    ) -> int:
        card_type = metadata["card_type"]
        game = metadata["game"]
        category = metadata["category"]
        year = metadata.get("year")
        manufacturer = metadata.get("manufacturer")
        manufacturer_set = metadata.get("manufacturer_set")
        checklist_source = metadata.get("checklist_source")
        sport = game if card_type == "Sports" else None

        cur.execute(
            f"""
            SELECT id FROM {schema}.sets
            WHERE card_type = %s
              AND game = %s
              AND COALESCE(year, -1) = COALESCE(%s, -1)
              AND COALESCE(manufacturer, '') = COALESCE(%s, '')
              AND COALESCE(manufacturer_set, '') = COALESCE(%s, '')
              AND COALESCE(subset, '') = COALESCE(%s, '')
            """,
            (card_type, game, year, manufacturer, manufacturer_set, subset_name),
        )
        row = cur.fetchone()
        if row:
            return int(row[0])

        cur.execute(
            f"""
            INSERT INTO {schema}.sets (
                year, manufacturer, manufacturer_set, subset, sport,
                game, card_type, category, checklist_source
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                year,
                manufacturer,
                manufacturer_set,
                subset_name,
                sport,
                game,
                card_type,
                category,
                checklist_source,
            ),
        )
        inserted = cur.fetchone()
        assert inserted is not None
        return int(inserted[0])

    @staticmethod
    def _get_or_insert_team(
        cur: psycopg.Cursor[Any],
        schema: str,
        sport: str,
        team_name: str | None,
        cache: dict[tuple[str, str], int],
    ) -> int | None:
        if not team_name or not team_name.strip():
            return None
        clean_team = team_name.strip()
        norm = _normalize_entity_name(clean_team)
        if not norm:
            return None

        key = (sport, norm)
        if key in cache:
            return cache[key]

        cur.execute(
            f"""
            SELECT team_id
            FROM {schema}.team_aliases
            WHERE sport = %s AND alias_normalized = %s
            LIMIT 1
            """,
            (sport, norm),
        )
        alias_row = cur.fetchone()
        if alias_row:
            team_id = int(alias_row[0])
            cache[key] = team_id
            return team_id

        cur.execute(
            f"""
            INSERT INTO {schema}.teams (sport, team_name, normalized_name)
            VALUES (%s, %s, %s)
            ON CONFLICT (sport, normalized_name) DO UPDATE
                SET team_name = {schema}.teams.team_name
            RETURNING id
            """,
            (sport, clean_team, norm),
        )
        row = cur.fetchone()
        assert row is not None
        team_id = int(row[0])
        cache[key] = team_id
        return team_id

    @staticmethod
    def _resolve_player(
        cur: psycopg.Cursor[Any],
        schema: str,
        sport: str,
        player_name: str,
        cache: dict[tuple[str, str, int | None, str | None], tuple[int, bool]],
        team_id: int | None = None,
        position: str | None = None,
    ) -> tuple[int | None, bool]:
        """
        Resolve a player name to (player_id, needs_review):
          1. Check {schema}.player_aliases first.
          2. Check {schema}.players for (sport, normalized_name):
             - 0 rows -> insert canonical player (disambiguator=NULL).
             - 1 row  -> return that player_id with needs_review=False.
             - >1 rows (e.g. Will Smith C vs. Will Smith P) -> disambiguate via
               position or historical team_id; flag needs_review=True if still tied.
        """
        clean_player = player_name.strip()
        norm = _normalize_entity_name(clean_player)
        if not norm:
            return None, False

        norm_pos = position.strip().lower() if position and position.strip() else None
        cache_key = (sport, norm, team_id, norm_pos)
        if cache_key in cache:
            return cache[cache_key]

        # 1. Alias table lookup
        cur.execute(
            f"""
            SELECT player_id
            FROM {schema}.player_aliases
            WHERE sport = %s AND alias_normalized = %s
            LIMIT 1
            """,
            (sport, norm),
        )
        alias_row = cur.fetchone()
        if alias_row:
            res = (int(alias_row[0]), False)
            cache[cache_key] = res
            return res

        # 2. Candidate identity lookup
        cur.execute(
            f"""
            SELECT id, disambiguator
            FROM {schema}.players
            WHERE sport = %s AND normalized_name = %s
            ORDER BY id
            """,
            (sport, norm),
        )
        candidates = cur.fetchall()

        if not candidates:
            cur.execute(
                f"""
                INSERT INTO {schema}.players (sport, full_name, normalized_name, disambiguator)
                VALUES (%s, %s, %s, NULL)
                ON CONFLICT (sport, normalized_name, COALESCE(disambiguator, '')) DO UPDATE
                SET full_name = {schema}.players.full_name
                RETURNING id
                """,
                (sport, clean_player, norm),
            )
            inserted = cur.fetchone()
            assert inserted is not None
            res = (int(inserted[0]), False)
            cache[cache_key] = res
            return res

        if len(candidates) == 1:
            res = (int(candidates[0][0]), False)
            cache[cache_key] = res
            return res

        # Multiple candidates exist (e.g. Will Smith catcher vs. Will Smith pitcher)
        matched_ids: list[int] = []
        if norm_pos:
            for cid, disamb in candidates:
                if disamb and norm_pos in disamb.lower():
                    matched_ids.append(int(cid))

        if len(matched_ids) != 1 and team_id is not None:
            candidate_ids = [int(c[0]) for c in candidates]
            cur.execute(
                f"""
                SELECT DISTINCT cp.player_id
                FROM {schema}.card_players cp
                JOIN {schema}.cards c ON c.id = cp.card_id
                WHERE cp.player_id = ANY(%s)
                AND c.team_id = %s
                """,
                (candidate_ids, team_id),
            )
            team_matches = [int(r[0]) for r in cur.fetchall()]
            if len(team_matches) == 1:
                matched_ids = team_matches

        if len(matched_ids) == 1:
            res = (matched_ids[0], False)
            cache[cache_key] = res
            return res

        # Ambiguous tie (e.g., teamless redemption card for a shared name)
        res = (int(candidates[0][0]), True)
        cache[cache_key] = res
        return res

    def write_checklist(
        self,
        unified: dict[str, Any],
        content_hash: str | None = None,
        raw_text: str | None = None,
        schema: str | None = None,
    ) -> dict[str, int]:
        target = schema or self.schema
        if target not in _ALLOWED_SCHEMAS:
            raise ValueError(f"Unsupported target schema: {target!r}")

        metadata = unified["metadata"]
        subsets = unified.get("subsets", [])
        cards = unified.get("cards", [])
        sport = metadata["game"]
        is_sports = metadata.get("card_type") == "Sports"

        set_ids_by_subset: dict[str | None, int] = {}
        team_cache: dict[tuple[str, str], int] = {}
        player_cache: dict[tuple[str, str, int | None, str | None], tuple[int, bool]] = {}
        parallels_inserted = 0
        cards_inserted = 0

        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                for sub_obj in subsets:
                    sub_name = sub_obj.get("subset_name")
                    set_id = self._get_or_insert_set(cur, target, metadata, sub_name)
                    set_ids_by_subset[sub_name] = set_id

                    for p in sub_obj.get("parallels", []):
                        cur.execute(
                            f"""
                            INSERT INTO {target}.set_parallels (
                                set_id, parallel_name, serial_numbered,
                                serial_max, print_run, exclusive_to
                            )
                            VALUES (%s, %s, %s, %s, %s, %s)
                            ON CONFLICT (set_id, parallel_name) DO NOTHING
                            """,
                            (
                                set_id,
                                p["parallel_name"],
                                bool(p.get("serial_numbered", False)),
                                p.get("serial_max"),
                                p.get("print_run"),
                                p.get("exclusive_to"),
                            ),
                        )
                        parallels_inserted += cur.rowcount

                for card in cards:
                    sub_name = card.get("subset")
                    if sub_name not in set_ids_by_subset:
                        set_ids_by_subset[sub_name] = self._get_or_insert_set(
                            cur, target, metadata, sub_name
                        )
                    set_id = set_ids_by_subset[sub_name]
                    raw_team = card.get("team")
                    raw_pos = card.get("position")
                    team_id = (
                        self._get_or_insert_team(cur, target, sport, raw_team, team_cache)
                        if is_sports
                        else None
                    )

                    cur.execute(
                        f"""
                        INSERT INTO {target}.cards (
                            set_id, card_number, card_name, team, team_id,
                            position, rookie_card, language
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (set_id, card_number, card_name) DO UPDATE
                        SET team_id = COALESCE({target}.cards.team_id, EXCLUDED.team_id)
                        RETURNING id, (xmax = 0) AS was_inserted
                        """,
                        (
                            set_id,
                            str(card["card_number"]),
                            card["card_name"],
                            raw_team,
                            team_id,
                            raw_pos,
                            bool(card.get("rookie_card", False)),
                            card.get("language") or "English",
                        ),
                    )
                    card_row = cur.fetchone()
                    assert card_row is not None
                    card_id = int(card_row[0])
                    if card_row[1]:
                        cards_inserted += 1

                    if is_sports:
                        for slot_idx, p_name in enumerate(
                            _split_player_names(card["card_name"]), start=1
                        ):
                            player_id, needs_review = self._resolve_player(
                                cur,
                                target,
                                sport,
                                p_name,
                                player_cache,
                                team_id=team_id,
                                position=raw_pos,
                            )
                            if player_id is not None:
                                cur.execute(
                                    f"""
                                    INSERT INTO {target}.card_players (
                                        card_id, player_id, slot_order, needs_review
                                    )
                                    VALUES (%s, %s, %s, %s)
                                    ON CONFLICT (card_id, player_id) DO NOTHING
                                    """,
                                    (card_id, player_id, slot_idx, needs_review),
                                )

                raw_source = metadata.get("checklist_source") or "unknown"
                if raw_text is not None and set_ids_by_subset:
                    for sub_name, set_id in set_ids_by_subset.items():
                        sub_hash = self.compute_subset_hash(raw_text, metadata, sub_name)
                        canonical_name = self.build_mintcastiq_set_name(metadata, sub_name)
                        cur.execute(
                            f"""
                            INSERT INTO {target}.checklist_ingestions (
                                set_id, raw_source, content_hash,
                                ai_model, ai_version, mintcastiq_set_name
                            )
                            VALUES (%s, %s, %s, %s, %s, %s)
                            ON CONFLICT (content_hash) WHERE content_hash IS NOT NULL DO NOTHING
                            """,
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
                        f"""
                        INSERT INTO {target}.checklist_ingestions (
                            set_id, raw_source, content_hash,
                            ai_model, ai_version, mintcastiq_set_name
                        )
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (content_hash) WHERE content_hash IS NOT NULL DO NOTHING
                        """,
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

        unique_players = {pid for pid, _ in player_cache.values()}
        return {
            "sets": len(set_ids_by_subset),
            "parallels": parallels_inserted,
            "cards": cards_inserted,
            "teams": len(team_cache),
            "players": len(unique_players),
        }

    def promote_to_public(
        self,
        year: int | None = None,
        manufacturer: str | None = None,
        manufacturer_set: str | None = None,
        subset: str | None = None,
    ) -> dict[str, int]:
        """
        Atomically promote matching sets, parallels, teams, players, cards,
        card_players, and ingestion hashes from staging into public.
        """
        sets_promoted = 0
        parallels_promoted = 0
        cards_promoted = 0
        team_cache: dict[tuple[str, str], int] = {}
        player_cache: dict[tuple[str, str, int | None, str | None], tuple[int, bool]] = {}

        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        id, year, manufacturer, manufacturer_set, subset,
                        sport, game, card_type, category, checklist_source
                    FROM staging.sets
                    WHERE (%s::int IS NULL OR year = %s::int)
                    AND (%s::text IS NULL OR manufacturer = %s::text)
                    AND (%s::text IS NULL OR manufacturer_set = %s::text)
                    AND (%s::text IS NULL OR subset = %s::text)
                    ORDER BY id
                    """,
                    (
                        year, year,
                        manufacturer, manufacturer,
                        manufacturer_set, manufacturer_set,
                        subset, subset,
                    ),
                )
                stg_sets = cur.fetchall()

                for row in stg_sets:
                    (
                        stg_set_id, s_year, s_mfg, s_mfg_set, s_sub,
                        s_sport, s_game, s_type, s_cat, s_src,
                    ) = row
                    pub_meta = {
                        "year": s_year,
                        "manufacturer": s_mfg,
                        "manufacturer_set": s_mfg_set,
                        "game": s_game,
                        "card_type": s_type,
                        "category": s_cat,
                        "checklist_source": s_src,
                    }
                    pub_set_id = self._get_or_insert_set(cur, "public", pub_meta, s_sub)
                    sets_promoted += 1
                    is_sports = s_type == "Sports"

                    cur.execute(
                        """
                        INSERT INTO public.set_parallels (
                            set_id, parallel_name, serial_numbered,
                            serial_max, print_run, exclusive_to
                        )
                        SELECT
                            %s, parallel_name, serial_numbered,
                            serial_max, print_run, exclusive_to
                        FROM staging.set_parallels
                        WHERE set_id = %s
                        ON CONFLICT (set_id, parallel_name) DO NOTHING
                        """,
                        (pub_set_id, stg_set_id),
                    )
                    parallels_promoted += cur.rowcount

                    cur.execute(
                        """
                        SELECT id, card_number, card_name, team, position, rookie_card, language
                        FROM staging.cards
                        WHERE set_id = %s
                        ORDER BY id
                        """,
                        (stg_set_id,),
                    )
                    stg_cards = cur.fetchall()

                    for (
                        stg_card_id,
                        c_num,
                        c_name,
                        c_team,
                        c_pos,
                        c_rc,
                        c_lang,
                    ) in stg_cards:
                        pub_team_id = (
                            self._get_or_insert_team(cur, "public", s_game, c_team, team_cache)
                            if is_sports
                            else None
                        )

                        cur.execute(
                            """
                            INSERT INTO public.cards (
                                set_id, card_number, card_name, team, team_id,
                                position, rookie_card, language
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (set_id, card_number, card_name) DO UPDATE
                            SET team_id = COALESCE(public.cards.team_id, EXCLUDED.team_id)
                            RETURNING id, (xmax = 0) AS was_inserted
                            """,
                            (
                                pub_set_id,
                                c_num,
                                c_name,
                                c_team,
                                pub_team_id,
                                c_pos,
                                c_rc,
                                c_lang,
                            ),
                        )
                        pub_card_row = cur.fetchone()
                        assert pub_card_row is not None
                        pub_card_id = int(pub_card_row[0])
                        if pub_card_row[1]:
                            cards_promoted += 1

                        if is_sports:
                            cur.execute(
                                """
                                SELECT p.full_name, cp.slot_order, cp.needs_review
                                FROM staging.card_players cp
                                JOIN staging.players p ON p.id = cp.player_id
                                WHERE cp.card_id = %s
                                ORDER BY cp.slot_order
                                """,
                                (stg_card_id,),
                            )
                            stg_links = cur.fetchall()

                            if stg_links:
                                for p_full, slot_order, stg_review in stg_links:
                                    pub_pid, pub_review = self._resolve_player(
                                        cur,
                                        "public",
                                        s_game,
                                        p_full,
                                        player_cache,
                                        team_id=pub_team_id,
                                        position=c_pos,
                                    )
                                    if pub_pid is not None:
                                        cur.execute(
                                            """
                                            INSERT INTO public.card_players (
                                                card_id, player_id, slot_order, needs_review
                                            )
                                            VALUES (%s, %s, %s, %s)
                                            ON CONFLICT (card_id, player_id) DO NOTHING
                                            """,
                                            (
                                                pub_card_id,
                                                pub_pid,
                                                slot_order,
                                                bool(stg_review or pub_review),
                                            ),
                                        )
                            else:
                                for slot_idx, p_name in enumerate(
                                    _split_player_names(c_name), start=1
                                ):
                                    pub_pid, pub_review = self._resolve_player(
                                        cur,
                                        "public",
                                        s_game,
                                        p_name,
                                        player_cache,
                                        team_id=pub_team_id,
                                        position=c_pos,
                                    )
                                    if pub_pid is not None:
                                        cur.execute(
                                            """
                                            INSERT INTO public.card_players (
                                                card_id, player_id, slot_order, needs_review
                                            )
                                            VALUES (%s, %s, %s, %s)
                                            ON CONFLICT (card_id, player_id) DO NOTHING
                                            """,
                                            (pub_card_id, pub_pid, slot_idx, pub_review),
                                        )

                    cur.execute(
                        """
                        INSERT INTO public.checklist_ingestions (
                            set_id, raw_source, content_hash,
                            ai_model, ai_version, mintcastiq_set_name
                        )
                        SELECT
                            %s, raw_source, content_hash,
                            ai_model, ai_version, mintcastiq_set_name
                        FROM staging.checklist_ingestions
                        WHERE set_id = %s
                        ON CONFLICT (content_hash) WHERE content_hash IS NOT NULL DO NOTHING
                        """,
                        (pub_set_id, stg_set_id),
                    )
                    cur.execute(
                        "UPDATE staging.sets SET promoted_at = NOW() WHERE id = %s",
                        (stg_set_id,),
                    )

                conn.commit()

        unique_players = {pid for pid, _ in player_cache.values()}
        return {
            "sets": sets_promoted,
            "parallels": parallels_promoted,
            "cards": cards_promoted,
            "teams": len(team_cache),
            "players": len(unique_players),
        }
