"""Centralized SQL statements for staging and public checklist persistence."""

def select_set_sql(schema: str) -> str:
    return f"""
        SELECT id FROM {schema}.sets
        WHERE card_type = %s
          AND game = %s
          AND COALESCE(year, -1) = COALESCE(%s, -1)
          AND COALESCE(manufacturer, '') = COALESCE(%s, '')
          AND COALESCE(manufacturer_set, '') = COALESCE(%s, '')
          AND COALESCE(subset, '') = COALESCE(%s, '')
    """

def insert_set_sql(schema: str) -> str:
    return f"""
        INSERT INTO {schema}.sets (
            year, manufacturer, manufacturer_set, subset, sport,
            game, card_type, category, checklist_source
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
    """

def insert_parallel_sql(schema: str) -> str:
    return f"""
        INSERT INTO {schema}.set_parallels (
            set_id, parallel_name, serial_numbered,
            serial_max, print_run, exclusive_to
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (set_id, parallel_name) DO NOTHING
    """

def upsert_card_sql(schema: str) -> str:
    return f"""
        INSERT INTO {schema}.cards (
            set_id, card_number, card_name, team, team_id,
            position, rookie_card, language
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (set_id, card_number, card_name) DO UPDATE
            SET team_id = COALESCE({schema}.cards.team_id, EXCLUDED.team_id)
        RETURNING id, (xmax = 0) AS was_inserted
    """

def insert_card_team_sql(schema: str) -> str:
    return f"""
        INSERT INTO {schema}.card_teams (card_id, team_id, slot_order)
        VALUES (%s, %s, %s)
        ON CONFLICT (card_id, team_id) DO NOTHING
    """

def insert_card_player_sql(schema: str) -> str:
    return f"""
        INSERT INTO {schema}.card_players (card_id, player_id, slot_order, needs_review)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (card_id, player_id) DO NOTHING
    """

def insert_ingestion_sql(schema: str) -> str:
    return f"""
        INSERT INTO {schema}.checklist_ingestions (
            set_id, raw_source, content_hash,
            ai_model, ai_version, mintcastiq_set_name
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (content_hash) WHERE content_hash IS NOT NULL DO NOTHING
    """
