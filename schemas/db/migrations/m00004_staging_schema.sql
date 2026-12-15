BEGIN;

CREATE SCHEMA IF NOT EXISTS staging;

CREATE TABLE IF NOT EXISTS staging.sets (
    LIKE public.sets INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES
);
CREATE SEQUENCE IF NOT EXISTS staging.sets_id_seq OWNED BY staging.sets.id;
ALTER TABLE staging.sets ALTER COLUMN id SET DEFAULT nextval('staging.sets_id_seq');
ALTER TABLE staging.sets ADD COLUMN IF NOT EXISTS promoted_at TIMESTAMP;

CREATE TABLE IF NOT EXISTS staging.set_parallels (
    LIKE public.set_parallels INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES
);
CREATE SEQUENCE IF NOT EXISTS staging.set_parallels_id_seq OWNED BY staging.set_parallels.id;
ALTER TABLE staging.set_parallels ALTER COLUMN id SET DEFAULT nextval('staging.set_parallels_id_seq');
ALTER TABLE staging.set_parallels
    DROP CONSTRAINT IF EXISTS set_parallels_set_id_fkey,
    ADD CONSTRAINT set_parallels_set_id_fkey
        FOREIGN KEY (set_id) REFERENCES staging.sets(id) ON DELETE CASCADE;

CREATE TABLE IF NOT EXISTS staging.cards (
    LIKE public.cards INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES
);
CREATE SEQUENCE IF NOT EXISTS staging.cards_id_seq OWNED BY staging.cards.id;
ALTER TABLE staging.cards ALTER COLUMN id SET DEFAULT nextval('staging.cards_id_seq');
ALTER TABLE staging.cards
    DROP CONSTRAINT IF EXISTS cards_set_id_fkey,
    ADD CONSTRAINT cards_set_id_fkey
        FOREIGN KEY (set_id) REFERENCES staging.sets(id) ON DELETE CASCADE;

CREATE TABLE IF NOT EXISTS staging.checklist_ingestions (
    LIKE public.checklist_ingestions INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES
);
CREATE SEQUENCE IF NOT EXISTS staging.checklist_ingestions_id_seq OWNED BY staging.checklist_ingestions.id;
ALTER TABLE staging.checklist_ingestions ALTER COLUMN id SET DEFAULT nextval('staging.checklist_ingestions_id_seq');
ALTER TABLE staging.checklist_ingestions
    DROP CONSTRAINT IF EXISTS checklist_ingestions_set_id_fkey,
    ADD CONSTRAINT checklist_ingestions_set_id_fkey
        FOREIGN KEY (set_id) REFERENCES staging.sets(id) ON DELETE CASCADE;

CREATE OR REPLACE VIEW staging.v_sets AS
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
    FROM staging.sets s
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
    c.promoted_at,
    c.created_at,
    c.updated_at
FROM cleaned c;

COMMIT;
