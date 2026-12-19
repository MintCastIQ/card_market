from typing import Any

import psycopg

from pipeline.db.text_normalizer import (
    clean_display_name,
    normalize_entity_name,
    split_entity_names,
)

class EntityResolver:
    """Transaction-scoped resolver for canonical teams and players."""

    def __init__(self, allow_new_teams: bool = False) -> None:
        self.allow_new_teams = allow_new_teams
        self.team_cache: dict[tuple[str, str], int] = {}
        self.unresolved_teams: dict[tuple[str, str], str] = {}
        self.player_cache: dict[tuple[str, str, int | None, str | None], tuple[int, bool]] = {}

    @property
    def unique_team_count(self) -> int:
        return len(self.team_cache)

    @property
    def unique_player_count(self) -> int:
        return len({pid for pid, _ in self.player_cache.values()})

    def log_unresolved_teams(self, context: str) -> None:
        if not self.unresolved_teams:
            return
        print(
            f"[EntityResolver:{context}] Unresolved teams ({len(self.unresolved_teams)}):",
            flush=True,
        )
        for (sport, norm), raw_display in sorted(self.unresolved_teams.items()):
            print(f"  - [{sport}] {raw_display!r} (norm={norm!r})", flush=True)

    def get_or_insert_team(
        self,
        cur: psycopg.Cursor[Any],
        schema: str,
        sport: str,
        team_name: str | None,
    ) -> int | None:
        if not team_name or not team_name.strip():
            return None
        clean_team = clean_display_name(team_name)
        norm = normalize_entity_name(clean_team)
        if not clean_team or not norm:
            return None

        key = (sport, norm)
        if key in self.team_cache:
            return self.team_cache[key]
        if key in self.unresolved_teams:
            return None

        cur.execute(
            f"SELECT team_id FROM {schema}.team_aliases "
            "WHERE sport = %s AND alias_normalized = %s LIMIT 1",
            (sport, norm),
        )
        alias_row = cur.fetchone()
        if alias_row:
            team_id = int(alias_row[0])
            self.team_cache[key] = team_id
            return team_id

        cur.execute(
            f"SELECT id FROM {schema}.teams "
            "WHERE sport = %s AND normalized_name = %s LIMIT 1",
            (sport, norm),
        )
        team_row = cur.fetchone()
        if team_row:
            team_id = int(team_row[0])
            self.team_cache[key] = team_id
            return team_id

        if not self.allow_new_teams:
            self.unresolved_teams[key] = clean_team
            return None

        cur.execute(
            f"INSERT INTO {schema}.teams (sport, team_name, normalized_name) "
            "VALUES (%s, %s, %s) "
            "ON CONFLICT (sport, normalized_name) DO UPDATE "
            f"SET team_name = {schema}.teams.team_name RETURNING id",
            (sport, clean_team, norm),
        )
        row = cur.fetchone()
        assert row is not None
        team_id = int(row[0])
        self.team_cache[key] = team_id
        return team_id

    def resolve_card_teams(
        self,
        cur: psycopg.Cursor[Any],
        schema: str,
        sport: str,
        raw_team: str | None,
    ) -> tuple[int | None, list[int]]:
        if not raw_team or not raw_team.strip():
            return None, []
        team_ids: list[int] = []
        for t_part in split_entity_names(raw_team):
            tid = self.get_or_insert_team(cur, schema, sport, t_part)
            if tid is not None and tid not in team_ids:
                team_ids.append(tid)
        primary_team_id = team_ids[0] if len(team_ids) == 1 else None
        return primary_team_id, team_ids

    def resolve_player(
        self,
        cur: psycopg.Cursor[Any],
        schema: str,
        sport: str,
        player_name: str,
        team_id: int | None = None,
        position: str | None = None,
    ) -> tuple[int | None, bool]:
        clean_player = clean_display_name(player_name)
        norm = normalize_entity_name(clean_player)
        if not clean_player or not norm:
            return None, False

        norm_pos = position.strip().lower() if position and position.strip() else None
        cache_key = (sport, norm, team_id, norm_pos)
        if cache_key in self.player_cache:
            return self.player_cache[cache_key]

        cur.execute(
            f"SELECT player_id FROM {schema}.player_aliases "
            "WHERE sport = %s AND alias_normalized = %s LIMIT 1",
            (sport, norm),
        )
        alias_row = cur.fetchone()
        if alias_row:
            res = (int(alias_row[0]), False)
            self.player_cache[cache_key] = res
            return res

        cur.execute(
            f"SELECT id, disambiguator FROM {schema}.players "
            "WHERE sport = %s AND normalized_name = %s ORDER BY id",
            (sport, norm),
        )
        candidates = cur.fetchall()

        if not candidates:
            cur.execute(
                f"INSERT INTO {schema}.players (sport, full_name, normalized_name, disambiguator) "
                "VALUES (%s, %s, %s, NULL) "
                "ON CONFLICT (sport, normalized_name, COALESCE(disambiguator, '')) DO UPDATE "
                f"SET full_name = {schema}.players.full_name RETURNING id",
                (sport, clean_player, norm),
            )
            inserted = cur.fetchone()
            assert inserted is not None
            res = (int(inserted[0]), False)
            self.player_cache[cache_key] = res
            return res

        if len(candidates) == 1:
            res = (int(candidates[0][0]), False)
            self.player_cache[cache_key] = res
            return res

        matched_ids = [
            int(cid)
            for cid, disamb in candidates
            if norm_pos and disamb and norm_pos in disamb.lower()
        ]
        if len(matched_ids) != 1 and team_id is not None:
            candidate_ids = [int(c[0]) for c in candidates]
            cur.execute(
                f"SELECT DISTINCT cp.player_id FROM {schema}.card_players cp "
                f"JOIN {schema}.cards c ON c.id = cp.card_id "
                f"LEFT JOIN {schema}.card_teams ct ON ct.card_id = c.id "
                "WHERE cp.player_id = ANY(%s) AND (c.team_id = %s OR ct.team_id = %s)",
                (candidate_ids, team_id, team_id),
            )
            team_matches = [int(r[0]) for r in cur.fetchall()]
            if len(team_matches) == 1:
                matched_ids = team_matches

        res = (matched_ids[0], False) if len(matched_ids) == 1 else (int(candidates[0][0]), True)
        self.player_cache[cache_key] = res
        return res
