from collections.abc import Callable
from typing import Any

import psycopg

from pipeline.db.connection import DatabaseConnectionManager
from pipeline.db.entity_resolver import EntityResolver
from pipeline.db.queries import (
    insert_card_player_sql,
    insert_card_team_sql,
    upsert_card_parallel_sql,
    upsert_card_sql,
    upsert_parallel_sql,
)
from pipeline.db.text_normalizer import split_entity_names

class StagingPromoter:
    """Promotes sets, parallels, card_parallels, teams, players, and cards to public."""

    def __init__(
        self,
        db_manager: DatabaseConnectionManager,
        set_resolver: Callable[[psycopg.Cursor[Any], str, dict[str, Any], str | None], int],
    ) -> None:
        self.db = db_manager
        self._get_or_insert_set = set_resolver

    def _promote_card(
        self,
        cur: psycopg.Cursor[Any],
        resolver: EntityResolver,
        pub_set_id: int,
        sport: str,
        is_sports: bool,
        stg_card: tuple[Any, ...],
    ) -> tuple[int, bool]:
        stg_card_id, c_num, c_name, c_team, c_pos, c_rc, c_lang = stg_card
        clean_team = (
            " / ".join(split_entity_names(c_team)) if c_team and c_team.strip() else None
        )
        clean_card = " / ".join(split_entity_names(c_name)) if is_sports else c_name
        pub_team_id, pub_team_ids = (
            resolver.resolve_card_teams(cur, "public", sport, c_team)
            if is_sports
            else (None, [])
        )
        cur.execute(
            upsert_card_sql("public"),
            (pub_set_id, c_num, clean_card, clean_team, pub_team_id, c_pos, c_rc, c_lang),
        )
        pub_card_row = cur.fetchone()
        assert pub_card_row is not None
        pub_card_id, was_inserted = int(pub_card_row[0]), bool(pub_card_row[1])
        if is_sports:
            for slot_idx, tid in enumerate(pub_team_ids, start=1):
                cur.execute(insert_card_team_sql("public"), (pub_card_id, tid, slot_idx))
            cur.execute(
                "SELECT p.full_name, cp.slot_order, cp.needs_review "
                "FROM staging.card_players cp JOIN staging.players p ON p.id = cp.player_id "
                "WHERE cp.card_id = %s ORDER BY cp.slot_order",
                (stg_card_id,),
            )
            stg_links = cur.fetchall()
            items = (
                stg_links
                if stg_links
                else [(n, i, False) for i, n in enumerate(split_entity_names(clean_card), 1)]
            )
            for p_full, slot_order, stg_review in items:
                pub_pid, pub_review = resolver.resolve_player(
                    cur, "public", sport, p_full, team_id=pub_team_id, position=c_pos
                )
                if pub_pid is not None:
                    cur.execute(
                        insert_card_player_sql("public"),
                        (pub_card_id, pub_pid, slot_order, bool(stg_review or pub_review)),
                    )
        return pub_card_id, was_inserted

    def promote_to_public(
        self,
        year: int | None = None,
        manufacturer: str | None = None,
        manufacturer_set: str | None = None,
        subset: str | None = None,
    ) -> dict[str, int]:
        sets_promoted = parallels_promoted = cards_promoted = 0
        resolver = EntityResolver()
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, year, manufacturer, manufacturer_set, subset, "
                    "sport, game, card_type, category, checklist_source FROM staging.sets "
                    "WHERE (%s::int IS NULL OR year = %s::int) "
                    "AND (%s::text IS NULL OR manufacturer = %s::text) "
                    "AND (%s::text IS NULL OR manufacturer_set = %s::text) "
                    "AND (%s::text IS NULL OR subset = %s::text) ORDER BY id",
                    (year, year, manufacturer, manufacturer, manufacturer_set, manufacturer_set, subset, subset),
                )
                for row in cur.fetchall():
                    stg_id, s_yr, s_mfg, s_mset, s_sub, _, s_game, s_type, s_cat, s_src = row
                    pub_meta = {
                        "year": s_yr, "manufacturer": s_mfg, "manufacturer_set": s_mset,
                        "game": s_game, "card_type": s_type, "category": s_cat,
                        "checklist_source": s_src,
                    }
                    pub_set_id = self._get_or_insert_set(cur, "public", pub_meta, s_sub)
                    sets_promoted += 1
                    par_id_map: dict[int, int] = {}
                    cur.execute(
                        "SELECT id, parallel_name, serial_numbered, serial_max, "
                        "print_run, exclusive_to, has_explicit_card_parallels "
                        "FROM staging.set_parallels WHERE set_id = %s ORDER BY id",
                        (stg_id,),
                    )
                    for stg_pid, p_name, s_num, s_max, p_run, excl, has_exp in cur.fetchall():
                        cur.execute(
                            upsert_parallel_sql("public"),
                            (pub_set_id, p_name, s_num, s_max, p_run, excl, has_exp),
                        )
                        pub_p_row = cur.fetchone()
                        assert pub_p_row is not None
                        par_id_map[int(stg_pid)] = int(pub_p_row[0])
                        parallels_promoted += 1
                    card_id_map: dict[int, int] = {}
                    cur.execute(
                        "SELECT id, card_number, card_name, team, position, rookie_card, language "
                        "FROM staging.cards WHERE set_id = %s ORDER BY id",
                        (stg_id,),
                    )
                    for stg_card in cur.fetchall():
                        pub_cid, was_ins = self._promote_card(
                            cur, resolver, pub_set_id, s_game, s_type == "Sports", stg_card
                        )
                        card_id_map[int(stg_card[0])] = pub_cid
                        if was_ins:
                            cards_promoted += 1
                    if par_id_map and card_id_map:
                        cur.execute(
                            "SELECT card_id, parallel_id, serial_max FROM staging.card_parallels "
                            "WHERE parallel_id = ANY(%s)",
                            (list(par_id_map.keys()),),
                        )
                        for stg_cid, stg_pid, cp_smax in cur.fetchall():
                            pub_cid = card_id_map.get(int(stg_cid))
                            pub_pid = par_id_map.get(int(stg_pid))
                            if pub_cid is not None and pub_pid is not None:
                                cur.execute(upsert_card_parallel_sql("public"), (pub_cid, pub_pid, cp_smax))
                    cur.execute(
                        "INSERT INTO public.checklist_ingestions (set_id, raw_source, content_hash, "
                        "ai_model, ai_version, mintcastiq_set_name) "
                        "SELECT %s, raw_source, content_hash, ai_model, ai_version, mintcastiq_set_name "
                        "FROM staging.checklist_ingestions WHERE set_id = %s "
                        "ON CONFLICT (content_hash) WHERE content_hash IS NOT NULL DO NOTHING",
                        (pub_set_id, stg_id),
                    )
                    cur.execute("UPDATE staging.sets SET promoted_at = NOW() WHERE id = %s", (stg_id,))
            conn.commit()
        resolver.log_unresolved_teams("public")
        return {
            "sets": sets_promoted,
            "parallels": parallels_promoted,
            "cards": cards_promoted,
            "teams": resolver.unique_team_count,
            "players": resolver.unique_player_count,
        }
