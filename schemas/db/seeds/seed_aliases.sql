BEGIN;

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