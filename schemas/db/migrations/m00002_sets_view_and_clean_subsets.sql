BEGIN;

-- 1. Drop stored generated column and redundant set_name from raw table
DROP INDEX IF EXISTS public.idx_sets_unique_release;

ALTER TABLE public.sets
    DROP COLUMN IF EXISTS mintcastiq_set_name,
    DROP COLUMN IF EXISTS set_name;

-- 2. Unique constraint on strictly raw atomic attributes
CREATE UNIQUE INDEX idx_sets_unique_release
ON public.sets (
    card_type,
    game,
    COALESCE(year, -1),
    COALESCE(manufacturer, ''),
    COALESCE(manufacturer_set, ''),
    COALESCE(subset, '')
);

-- 3. View stripping trailing "Checklist" and building parent set_name + mintcastiq_set_name
CREATE OR REPLACE VIEW public.v_sets AS
WITH cleaned AS (
    SELECT
        s.*,
        NULLIF(
            TRIM(REGEXP_REPLACE(COALESCE(s.subset, ''), '\s+checklist\s*$', '', 'i')),
            ''
        ) AS clean_subset,
        TRIM(
            CONCAT_WS(' ', s.year::text, s.manufacturer, s.manufacturer_set)
        ) AS set_name
    FROM public.sets s
)
SELECT
    c.id,
    c.year,
    c.manufacturer,
    c.manufacturer_set,
    c.subset,
    c.clean_subset,
    c.sport,
    c.set_name,
    c.game,
    c.card_type,
    c.category,
    c.checklist_source,
    TRIM(
        CONCAT_WS(' ', c.year::text, c.manufacturer, c.manufacturer_set, c.clean_subset)
    ) || ' (' || COALESCE(c.sport, c.game) || ')' AS mintcastiq_set_name,
    c.created_at,
    c.updated_at
FROM cleaned c;

COMMIT;
