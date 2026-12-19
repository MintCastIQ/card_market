TRUNCATE
    -- ===========================
    -- m00004_staging_schema.sql
    -- ===========================
    staging.sets,
    staging.set_parallels,
    staging.cards,
    staging.checklist_ingestions,
    -- ===========================
    -- m00005_players_and_teams.sql
    -- ===========================
    staging.teams,
    staging.players,
    -- ===========================
    -- m00006_entity_aliases_and_disambiguation.sql
    -- ===========================
    staging.player_aliases,
    staging.team_aliases,
    -- ===========================
    -- m00007_card_teams.sql
    -- ===========================
    staging.card_teams
RESTART IDENTITY CASCADE;

TRUNCATE
    -- ===========================
    -- marketplace_schema.sql
    -- ===========================
    public.sets,
    public.cards,
    public.variants,
    public.checklist_ingestions,
    public.ai_normalization_logs,
    public.rarities,
    public.languages,
    public.tags,
    public.card_tags,
    public.set_parallels,
    -- ===========================
    -- m00005_players_and_teams.sql
    -- ===========================
    public.teams,
    public.players,
    public.card_players,
    -- ===========================
    -- m00006_entity_aliases_and_disambiguation.sql
    -- ===========================
    public.player_aliases,
    public.team_aliases,
    -- ===========================
    -- m00007_card_teams.sql
    -- ===========================
    public.card_teams
RESTART IDENTITY CASCADE;
