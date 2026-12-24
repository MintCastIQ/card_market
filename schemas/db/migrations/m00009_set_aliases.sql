CREATE TABLE IF NOT EXISTS public.set_aliases (
    manufacturer TEXT NOT NULL,
    manufacturer_set TEXT,
    year SMALLINT,
    alias_normalized TEXT NOT NULL,
    set_id INTEGER NOT NULL REFERENCES public.sets(id) ON DELETE CASCADE,
    PRIMARY KEY (manufacturer, alias_normalized, set_id)
);

CREATE TABLE IF NOT EXISTS staging.set_aliases (
    manufacturer TEXT NOT NULL,
    manufacturer_set TEXT,
    year SMALLINT,
    alias_normalized TEXT NOT NULL,
    set_id INTEGER NOT NULL REFERENCES staging.sets(id) ON DELETE CASCADE,
    PRIMARY KEY (manufacturer, alias_normalized, set_id)
);

DO $$
DECLARE
    target_schema TEXT;
BEGIN
    FOREACH target_schema IN ARRAY ARRAY['public', 'staging']
    LOOP
        EXECUTE format($sql$
            UPDATE %I.sets s
            SET subset = INITCAP(LOWER(s.subset))
            WHERE s.subset IS NOT NULL
              AND s.subset = UPPER(s.subset)
              AND s.subset ~ '[A-Z]'
              AND NOT EXISTS (
                  SELECT 1
                  FROM %I.sets other
                  WHERE other.id <> s.id
                    AND other.year IS NOT DISTINCT FROM s.year
                    AND other.manufacturer IS NOT DISTINCT FROM s.manufacturer
                    AND other.manufacturer_set IS NOT DISTINCT FROM s.manufacturer_set
                    AND LOWER(COALESCE(other.subset, '')) = LOWER(s.subset)
              )
        $sql$, target_schema, target_schema);

        EXECUTE format($sql$
            UPDATE %I.set_parallels p
            SET parallel_name = INITCAP(LOWER(p.parallel_name))
            WHERE p.parallel_name = UPPER(p.parallel_name)
              AND p.parallel_name ~ '[A-Z]'
              AND NOT EXISTS (
                  SELECT 1
                  FROM %I.set_parallels other
                  WHERE other.id <> p.id
                    AND other.set_id = p.set_id
                    AND LOWER(other.parallel_name) = LOWER(p.parallel_name)
              )
        $sql$, target_schema, target_schema);
    END LOOP;
END $$;
