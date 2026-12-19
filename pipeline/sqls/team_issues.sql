WITH normalized_cards AS (
    SELECT
        c.id AS card_id,
        c.set_id,
        c.card_number,
        c.card_name,
        c.team AS raw_team,
        c.team_id,
        s.sport,
        REGEXP_REPLACE(
            LOWER(TRIM(REGEXP_REPLACE(c.team, '[™®©]|\((?:TM|R)\)', '', 'gi'))),
            '\s+',
            ' ',
            'g'
        ) AS norm_team
    FROM staging.cards c
    JOIN staging.sets s ON s.id = c.set_id
    WHERE c.team IS NOT NULL
      AND TRIM(c.team) <> ''
      AND POSITION('/' IN c.team) = 0
),
expected_resolution AS (
    SELECT
        nc.*,
        COALESCE(ta.team_id, t_direct.id) AS expected_team_id
    FROM normalized_cards nc
    LEFT JOIN staging.team_aliases ta
      ON ta.sport = nc.sport
     AND ta.alias_normalized = nc.norm_team
    LEFT JOIN staging.teams t_direct
      ON t_direct.sport = nc.sport
     AND t_direct.normalized_name = nc.norm_team
)
SELECT
    er.card_id,
    er.set_id,
    er.card_number,
    er.card_name,
    er.raw_team,
    er.team_id AS current_team_id,
    t_cur.team_name AS current_team_name,
    er.expected_team_id,
    t_exp.team_name AS expected_team_name,
    CASE
        WHEN er.team_id IS NULL AND er.expected_team_id IS NULL THEN 'unresolved_team'
        WHEN er.team_id IS NULL AND er.expected_team_id IS NOT NULL THEN 'missing_team_id_backfill'
        WHEN er.team_id IS NOT NULL AND er.expected_team_id IS NULL THEN 'linked_without_exact_match'
        ELSE 'wrong_team_id'
    END AS issue_type
FROM expected_resolution er
LEFT JOIN staging.teams t_cur ON t_cur.id = er.team_id
LEFT JOIN staging.teams t_exp ON t_exp.id = er.expected_team_id
WHERE er.team_id IS DISTINCT FROM er.expected_team_id
ORDER BY issue_type, er.set_id, er.card_id;
