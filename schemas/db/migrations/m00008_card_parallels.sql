ALTER TABLE public.set_parallels
    ADD COLUMN IF NOT EXISTS has_explicit_card_parallels BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE staging.set_parallels
    ADD COLUMN IF NOT EXISTS has_explicit_card_parallels BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE IF NOT EXISTS public.card_parallels (
    card_id INTEGER NOT NULL REFERENCES public.cards(id) ON DELETE CASCADE,
    parallel_id INTEGER NOT NULL REFERENCES public.set_parallels(id) ON DELETE CASCADE,
    serial_max INTEGER,
    PRIMARY KEY (card_id, parallel_id)
);

CREATE INDEX IF NOT EXISTS idx_card_parallels_parallel_id
    ON public.card_parallels (parallel_id);

CREATE TABLE IF NOT EXISTS staging.card_parallels (
    card_id INTEGER NOT NULL REFERENCES staging.cards(id) ON DELETE CASCADE,
    parallel_id INTEGER NOT NULL REFERENCES staging.set_parallels(id) ON DELETE CASCADE,
    serial_max INTEGER,
    PRIMARY KEY (card_id, parallel_id)
);

CREATE INDEX IF NOT EXISTS idx_staging_card_parallels_parallel_id
    ON staging.card_parallels (parallel_id);
