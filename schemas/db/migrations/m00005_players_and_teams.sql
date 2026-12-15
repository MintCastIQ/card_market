BEGIN;

-- 1. Public Teams & Players
CREATE TABLE IF NOT EXISTS public.teams (
    id SERIAL PRIMARY KEY,
    sport TEXT NOT NULL,
    team_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (sport, normalized_name)
);

CREATE TABLE IF NOT EXISTS public.players (
    id SERIAL PRIMARY KEY,
    sport TEXT NOT NULL,
    full_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (sport, normalized_name)
);

ALTER TABLE public.cards
    ADD COLUMN IF NOT EXISTS team_id INTEGER REFERENCES public.teams(id);

CREATE TABLE IF NOT EXISTS public.card_players (
    card_id INTEGER NOT NULL REFERENCES public.cards(id) ON DELETE CASCADE,
    player_id INTEGER NOT NULL REFERENCES public.players(id) ON DELETE CASCADE,
    slot_order SMALLINT NOT NULL DEFAULT 1,
    PRIMARY KEY (card_id, player_id)
);

CREATE INDEX IF NOT EXISTS idx_cards_team_id ON public.cards(team_id);
CREATE INDEX IF NOT EXISTS idx_card_players_player_id ON public.card_players(player_id);

-- 2. Staging Teams & Players (mirrors public 1-to-1)
CREATE TABLE IF NOT EXISTS staging.teams (
    LIKE public.teams INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES
);
CREATE SEQUENCE IF NOT EXISTS staging.teams_id_seq OWNED BY staging.teams.id;
ALTER TABLE staging.teams ALTER COLUMN id SET DEFAULT nextval('staging.teams_id_seq');

CREATE TABLE IF NOT EXISTS staging.players (
    LIKE public.players INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES
);
CREATE SEQUENCE IF NOT EXISTS staging.players_id_seq OWNED BY staging.players.id;
ALTER TABLE staging.players ALTER COLUMN id SET DEFAULT nextval('staging.players_id_seq');

ALTER TABLE staging.cards
    ADD COLUMN IF NOT EXISTS team_id INTEGER REFERENCES staging.teams(id);

CREATE TABLE IF NOT EXISTS staging.card_players (
    card_id INTEGER NOT NULL REFERENCES staging.cards(id) ON DELETE CASCADE,
    player_id INTEGER NOT NULL REFERENCES staging.players(id) ON DELETE CASCADE,
    slot_order SMALLINT NOT NULL DEFAULT 1,
    PRIMARY KEY (card_id, player_id)
);

CREATE INDEX IF NOT EXISTS idx_staging_cards_team_id ON staging.cards(team_id);
CREATE INDEX IF NOT EXISTS idx_staging_card_players_player_id ON staging.card_players(player_id);

COMMIT;
