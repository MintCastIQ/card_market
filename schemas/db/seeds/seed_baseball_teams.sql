BEGIN;

ALTER TABLE public.teams
    ADD COLUMN IF NOT EXISTS franchise_code TEXT,
    ADD COLUMN IF NOT EXISTS era_start_year SMALLINT,
    ADD COLUMN IF NOT EXISTS era_end_year SMALLINT;

ALTER TABLE staging.teams
    ADD COLUMN IF NOT EXISTS franchise_code TEXT,
    ADD COLUMN IF NOT EXISTS era_start_year SMALLINT,
    ADD COLUMN IF NOT EXISTS era_end_year SMALLINT;

DO $$
DECLARE
    target_schema TEXT;
BEGIN
    FOREACH target_schema IN ARRAY ARRAY['public', 'staging']
    LOOP
        EXECUTE format($sql$
            INSERT INTO %I.teams (
                sport, team_name, normalized_name,
                franchise_code, era_start_year, era_end_year
            )
            VALUES
                ('Baseball', 'Arizona Diamondbacks', 'arizona diamondbacks', 'MLB_01', 1998, NULL),
                ('Baseball', 'Atlanta Braves', 'atlanta braves', 'MLB_02', 1966, NULL),
                ('Baseball', 'Milwaukee Braves', 'milwaukee braves', 'MLB_02', 1953, 1965),
                ('Baseball', 'Baltimore Orioles', 'baltimore orioles', 'MLB_03', 1954, NULL),
                ('Baseball', 'St. Louis Browns', 'st. louis browns', 'MLB_03', 1902, 1953),
                ('Baseball', 'Boston Red Sox', 'boston red sox', 'MLB_04', 1908, NULL),
                ('Baseball', 'Chicago Cubs', 'chicago cubs', 'MLB_05', 1903, NULL),
                ('Baseball', 'Chicago White Sox', 'chicago white sox', 'MLB_06', 1904, NULL),
                ('Baseball', 'Cincinnati Reds', 'cincinnati reds', 'MLB_07', 1890, NULL),
                ('Baseball', 'Cleveland Guardians', 'cleveland guardians', 'MLB_08', 2022, NULL),
                ('Baseball', 'Cleveland Indians', 'cleveland indians', 'MLB_08', 1915, 2021),
                ('Baseball', 'Colorado Rockies', 'colorado rockies', 'MLB_09', 1993, NULL),
                ('Baseball', 'Detroit Tigers', 'detroit tigers', 'MLB_10', 1901, NULL),
                ('Baseball', 'Houston Astros', 'houston astros', 'MLB_11', 1965, NULL),
                ('Baseball', 'Kansas City Royals', 'kansas city royals', 'MLB_12', 1969, NULL),
                ('Baseball', 'Los Angeles Angels', 'los angeles angels', 'MLB_13', 2016, NULL),
                ('Baseball', 'California Angels', 'california angels', 'MLB_13', 1965, 1996),
                ('Baseball', 'Anaheim Angels', 'anaheim angels', 'MLB_13', 1997, 2004),
                ('Baseball', 'Los Angeles Dodgers', 'los angeles dodgers', 'MLB_14', 1958, NULL),
                ('Baseball', 'Brooklyn Dodgers', 'brooklyn dodgers', 'MLB_14', 1932, 1957),
                ('Baseball', 'Miami Marlins', 'miami marlins', 'MLB_15', 2012, NULL),
                ('Baseball', 'Florida Marlins', 'florida marlins', 'MLB_15', 1993, 2011),
                ('Baseball', 'Milwaukee Brewers', 'milwaukee brewers', 'MLB_16', 1970, NULL),
                ('Baseball', 'Minnesota Twins', 'minnesota twins', 'MLB_17', 1961, NULL),
                ('Baseball', 'New York Mets', 'new york mets', 'MLB_18', 1962, NULL),
                ('Baseball', 'New York Yankees', 'new york yankees', 'MLB_19', 1913, NULL),
                ('Baseball', 'Athletics', 'athletics', 'MLB_20', 2025, NULL),
                ('Baseball', 'Oakland Athletics', 'oakland athletics', 'MLB_20', 1968, 2024),
                ('Baseball', 'Philadelphia Athletics', 'philadelphia athletics', 'MLB_20', 1901, 1954),
                ('Baseball', 'Philadelphia Phillies', 'philadelphia phillies', 'MLB_21', 1890, NULL),
                ('Baseball', 'Pittsburgh Pirates', 'pittsburgh pirates', 'MLB_22', 1891, NULL),
                ('Baseball', 'San Diego Padres', 'san diego padres', 'MLB_23', 1969, NULL),
                ('Baseball', 'San Francisco Giants', 'san francisco giants', 'MLB_24', 1958, NULL),
                ('Baseball', 'New York Giants', 'new york giants', 'MLB_24', 1885, 1957),
                ('Baseball', 'Seattle Mariners', 'seattle mariners', 'MLB_25', 1977, NULL),
                ('Baseball', 'St. Louis Cardinals', 'st. louis cardinals', 'MLB_26', 1900, NULL),
                ('Baseball', 'Tampa Bay Rays', 'tampa bay rays', 'MLB_27', 2008, NULL),
                ('Baseball', 'Tampa Bay Devil Rays', 'tampa bay devil rays', 'MLB_27', 1998, 2007),
                ('Baseball', 'Texas Rangers', 'texas rangers', 'MLB_28', 1972, NULL),
                ('Baseball', 'Toronto Blue Jays', 'toronto blue jays', 'MLB_29', 1977, NULL),
                ('Baseball', 'Washington Nationals', 'washington nationals', 'MLB_30', 2005, NULL),
                ('Baseball', 'Montréal Expos', 'montreal expos', 'MLB_30', 1969, 2004),
                ('Baseball', 'USA', 'usa', 'WBC', NULL, NULL),
                ('Baseball', 'Dominican Republic', 'dominican republic', 'WBC', NULL, NULL),
                ('Baseball', 'Japan', 'japan', 'WBC', NULL, NULL),
                ('Baseball', 'Cuba', 'cuba', 'WBC', NULL, NULL),
                ('Baseball', 'Mexico', 'mexico', 'WBC', NULL, NULL),
                ('Baseball', 'Venezuela', 'venezuela', 'WBC', NULL, NULL),
                ('Baseball', 'Puerto Rico', 'puerto rico', 'WBC', NULL, NULL),
                ('Baseball', 'Canada', 'canada', 'WBC', NULL, NULL),
                ('Baseball', 'Israel', 'israel', 'WBC', NULL, NULL),
                ('Baseball', 'Netherlands', 'netherlands', 'WBC', NULL, NULL),
                ('Baseball', 'Great Britain', 'great britain', 'WBC', NULL, NULL),
                ('Baseball', 'Italy', 'italy', 'WBC', NULL, NULL),
                ('Baseball', 'Colombia', 'colombia', 'WBC', NULL, NULL),
                ('Baseball', 'South Korea', 'south korea', 'WBC', NULL, NULL),
                ('Baseball', 'Homestead Grays', 'homestead grays', NULL, NULL, NULL),
                ('Baseball', 'Washington Senators', 'washington senators', NULL, NULL, NULL),
                ('Baseball', 'Georgia Tech Yellow Jackets', 'georgia tech yellow jackets', NULL, NULL, NULL),
                ('Baseball', 'Stanford Cardinal', 'stanford cardinal', NULL, NULL, NULL),
                ('Baseball', 'Texas A&M Aggies', 'texas a&m aggies', NULL, NULL, NULL),
                ('Baseball', 'Yomiuri Giants', 'yomiuri giants', 'NPB_YG', 1947, NULL),
                ('Baseball', 'Australia', 'australia', 'WBC', NULL, NULL),
                ('Baseball', 'Brazil', 'brazil', 'WBC', NULL, NULL),
                ('Baseball', 'Chinese Taipei', 'chinese taipei', 'WBC', NULL, NULL),
                ('Baseball', 'Czechia', 'czechia', 'WBC', NULL, NULL),
                ('Baseball', 'Nicaragua', 'nicaragua', 'WBC', NULL, NULL),
                ('Baseball', 'Panama', 'panama', 'WBC', NULL, NULL)
            ON CONFLICT (sport, normalized_name) DO UPDATE
                SET franchise_code = COALESCE(%I.teams.franchise_code, EXCLUDED.franchise_code),
                    era_start_year = COALESCE(%I.teams.era_start_year, EXCLUDED.era_start_year),
                    era_end_year   = COALESCE(%I.teams.era_end_year, EXCLUDED.era_end_year)
        $sql$, target_schema, target_schema, target_schema, target_schema);

        EXECUTE format($sql$
            INSERT INTO %I.team_aliases (sport, alias_normalized, team_id)
            SELECT 'Baseball', v.alias_norm, t.id
            FROM (VALUES
                ('cleveland', 'cleveland guardians'),
                ('angels', 'los angeles angels'),
                ('oakland a''s', 'oakland athletics'),
                ('isreal', 'israel'),
                ('san francisco', 'san francisco giants'),
                ('san francisco giants', 'san francisco giants'),
                ('san francsico giants', 'san francisco giants'),
                ('team usa', 'usa'),
                ('anaheim los angeles angels', 'los angeles angels'),
                ('expos', 'montreal expos'),
                ('korea', 'south korea'),
                ('united states', 'usa')
            ) AS v(alias_norm, canonical_norm)
            JOIN %I.teams t
              ON t.sport = 'Baseball'
             AND t.normalized_name = v.canonical_norm
            WHERE v.alias_norm <> v.canonical_norm
            ON CONFLICT (sport, alias_normalized) DO NOTHING
        $sql$, target_schema, target_schema);
    END LOOP;
END $$;

COMMIT;
