BEGIN;

-- =====================================================================
-- 1. DISAMBIGUATION ON PLAYERS & REVIEW FLAG ON CARD_PLAYERS
-- =====================================================================
ALTER TABLE public.players
    ADD COLUMN IF NOT EXISTS disambiguator TEXT;

ALTER TABLE public.players
    DROP CONSTRAINT IF EXISTS players_sport_normalized_name_key;

CREATE UNIQUE INDEX IF NOT EXISTS idx_players_unique_identity
ON public.players (sport, normalized_name, COALESCE(disambiguator, ''));

ALTER TABLE public.card_players
    ADD COLUMN IF NOT EXISTS needs_review BOOLEAN NOT NULL DEFAULT FALSE;

-- Mirror on staging
ALTER TABLE staging.players
    ADD COLUMN IF NOT EXISTS disambiguator TEXT;

ALTER TABLE staging.players
    DROP CONSTRAINT IF EXISTS players_sport_normalized_name_key;

CREATE UNIQUE INDEX IF NOT EXISTS idx_staging_players_unique_identity
ON staging.players (sport, normalized_name, COALESCE(disambiguator, ''));

ALTER TABLE staging.card_players
    ADD COLUMN IF NOT EXISTS needs_review BOOLEAN NOT NULL DEFAULT FALSE;

-- =====================================================================
-- 2. PUBLIC & STAGING ALIAS TABLES
-- =====================================================================
CREATE TABLE IF NOT EXISTS public.player_aliases (
    id SERIAL PRIMARY KEY,
    sport TEXT NOT NULL,
    alias_normalized TEXT NOT NULL,
    player_id INTEGER NOT NULL REFERENCES public.players(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (sport, alias_normalized)
);

CREATE TABLE IF NOT EXISTS public.team_aliases (
    id SERIAL PRIMARY KEY,
    sport TEXT NOT NULL,
    alias_normalized TEXT NOT NULL,
    team_id INTEGER NOT NULL REFERENCES public.teams(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (sport, alias_normalized)
);

CREATE TABLE IF NOT EXISTS staging.player_aliases (
    id SERIAL PRIMARY KEY,
    sport TEXT NOT NULL,
    alias_normalized TEXT NOT NULL,
    player_id INTEGER NOT NULL REFERENCES staging.players(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (sport, alias_normalized)
);

CREATE TABLE IF NOT EXISTS staging.team_aliases (
    id SERIAL PRIMARY KEY,
    sport TEXT NOT NULL,
    alias_normalized TEXT NOT NULL,
    team_id INTEGER NOT NULL REFERENCES staging.teams(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (sport, alias_normalized)
);

-- =====================================================================
-- 3. SEED KNOWN BASEBALL ALIASES (WHEN CANONICAL ENTITIES EXIST)
-- =====================================================================
INSERT INTO public.player_aliases (sport, alias_normalized, player_id)
SELECT 'Baseball', 'ichiro', id
FROM public.players
WHERE sport = 'Baseball' AND normalized_name = 'ichiro suzuki' AND disambiguator IS NULL
ON CONFLICT (sport, alias_normalized) DO NOTHING;

INSERT INTO staging.player_aliases (sport, alias_normalized, player_id)
SELECT 'Baseball', 'ichiro', id
FROM staging.players
WHERE sport = 'Baseball' AND normalized_name = 'ichiro suzuki' AND disambiguator IS NULL
ON CONFLICT (sport, alias_normalized) DO NOTHING;

INSERT INTO public.team_aliases (sport, alias_normalized, team_id)
SELECT 'Baseball', 'oakland a''s', id
FROM public.teams
WHERE sport = 'Baseball' AND normalized_name = 'oakland athletics'
ON CONFLICT (sport, alias_normalized) DO NOTHING;

INSERT INTO staging.team_aliases (sport, alias_normalized, team_id)
SELECT 'Baseball', 'oakland a''s', id
FROM staging.teams
WHERE sport = 'Baseball' AND normalized_name = 'oakland athletics'
ON CONFLICT (sport, alias_normalized) DO NOTHING;

COMMIT;
