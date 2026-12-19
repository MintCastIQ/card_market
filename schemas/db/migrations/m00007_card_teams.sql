BEGIN;

CREATE TABLE IF NOT EXISTS public.card_teams (
    card_id INTEGER NOT NULL REFERENCES public.cards(id) ON DELETE CASCADE,
    team_id INTEGER NOT NULL REFERENCES public.teams(id) ON DELETE CASCADE,
    slot_order SMALLINT NOT NULL DEFAULT 1,
    PRIMARY KEY (card_id, team_id)
);

CREATE INDEX IF NOT EXISTS idx_card_teams_team_id ON public.card_teams(team_id);

CREATE TABLE IF NOT EXISTS staging.card_teams (
    card_id INTEGER NOT NULL REFERENCES staging.cards(id) ON DELETE CASCADE,
    team_id INTEGER NOT NULL REFERENCES staging.teams(id) ON DELETE CASCADE,
    slot_order SMALLINT NOT NULL DEFAULT 1,
    PRIMARY KEY (card_id, team_id)
);

CREATE INDEX IF NOT EXISTS idx_staging_card_teams_team_id ON staging.card_teams(team_id);

COMMIT;
