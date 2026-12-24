DO $$
DECLARE
    target_schema TEXT;
BEGIN
    FOREACH target_schema IN ARRAY ARRAY['public', 'staging']
    LOOP
        EXECUTE format($sql$
            INSERT INTO %I.set_aliases (
                manufacturer, manufacturer_set, year, alias_normalized, set_id
            )
            SELECT
                v.manufacturer,
                v.manufacturer_set,
                v.year,
                v.alias_normalized,
                s.id
            FROM (VALUES
                ('Topps', 'Series 2', 2023::smallint, 'base cards', 'series 2 - base set'),
                ('Topps', 'Series 2', 2023::smallint, 'baseball stars auto', 'baseball stars autographs'),
                ('Topps', 'Series 2', 2023::smallint, 'baseball stars dual auto', 'baseball stars dual autographs'),
                ('Topps', 'Series 2', 2023::smallint, '1988 topps baseball auto cards', '1988 topps baseball autograph cards'),
                ('Topps', 'Series 2', 2023::smallint, '1988 topps baseball all star auto cards', '1988 topps baseball all stars autograph cards'),
                ('Topps', 'Series 2', 2023::smallint, 'major league material auto cards', 'major league material autographs cards'),
                ('Topps', 'Series 2', 2023::smallint, 'crowning achievements commemorative patch cards', 'crowning achievements commemorative patch autograph'),
                ('Topps', 'Series 2', 2023::smallint, 'topps reverence auto patch cards', 'topps reverence autograph patch cards'),
                ('Topps', 'Allen & Ginter', 2024::smallint, 'base cards', 'base'),
                ('Topps', 'Allen & Ginter', 2024::smallint, 'base card', 'base'),
                ('Topps', 'Allen & Ginter', 2024::smallint, 'a g autograph full size cards', 'full size autograph cards')
            ) AS v(manufacturer, manufacturer_set, year, alias_normalized, subset_lower)
            JOIN %I.sets s
              ON s.manufacturer = v.manufacturer
             AND s.manufacturer_set = v.manufacturer_set
             AND s.year = v.year
             AND LOWER(COALESCE(s.subset, '')) = v.subset_lower
            ON CONFLICT (manufacturer, alias_normalized, set_id) DO NOTHING
        $sql$, target_schema, target_schema);
    END LOOP;
END $$;
