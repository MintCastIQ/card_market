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
                ('Football', 'Arizona Cardinals', 'arizona cardinals', 'NFL_01', 1994, NULL),
                ('Football', 'Phoenix Cardinals', 'phoenix cardinals', 'NFL_01', 1988, 1993),
                ('Football', 'St. Louis Cardinals', 'st. louis cardinals', 'NFL_01', 1960, 1987),
                ('Football', 'Atlanta Falcons', 'atlanta falcons', 'NFL_02', 1966, NULL),
                ('Football', 'Baltimore Ravens', 'baltimore ravens', 'NFL_03', 1996, NULL),
                ('Football', 'Buffalo Bills', 'buffalo bills', 'NFL_04', 1960, NULL),
                ('Football', 'Carolina Panthers', 'carolina panthers', 'NFL_05', 1995, NULL),
                ('Football', 'Chicago Bears', 'chicago bears', 'NFL_06', 1922, NULL),
                ('Football', 'Cincinnati Bengals', 'cincinnati bengals', 'NFL_07', 1968, NULL),
                ('Football', 'Cleveland Browns', 'cleveland browns', 'NFL_08', 1946, NULL),
                ('Football', 'Dallas Cowboys', 'dallas cowboys', 'NFL_09', 1960, NULL),
                ('Football', 'Denver Broncos', 'denver broncos', 'NFL_10', 1960, NULL),
                ('Football', 'Detroit Lions', 'detroit lions', 'NFL_11', 1934, NULL),
                ('Football', 'Green Bay Packers', 'green bay packers', 'NFL_12', 1921, NULL),
                ('Football', 'Houston Texans', 'houston texans', 'NFL_13', 2002, NULL),
                ('Football', 'Indianapolis Colts', 'indianapolis colts', 'NFL_14', 1984, NULL),
                ('Football', 'Baltimore Colts', 'baltimore colts', 'NFL_14', 1953, 1983),
                ('Football', 'Jacksonville Jaguars', 'jacksonville jaguars', 'NFL_15', 1995, NULL),
                ('Football', 'Kansas City Chiefs', 'kansas city chiefs', 'NFL_16', 1963, NULL),
                ('Football', 'Dallas Texans', 'dallas texans', 'NFL_16', 1960, 1962),
                ('Football', 'Las Vegas Raiders', 'las vegas raiders', 'NFL_17', 2020, NULL),
                ('Football', 'Oakland Raiders', 'oakland raiders', 'NFL_17', 1960, 2019),
                ('Football', 'Los Angeles Raiders', 'los angeles raiders', 'NFL_17', 1982, 1994),
                ('Football', 'Los Angeles Chargers', 'los angeles chargers', 'NFL_18', 2017, NULL),
                ('Football', 'San Diego Chargers', 'san diego chargers', 'NFL_18', 1961, 2016),
                ('Football', 'Los Angeles Rams', 'los angeles rams', 'NFL_19', 2016, NULL),
                ('Football', 'St. Louis Rams', 'st. louis rams', 'NFL_19', 1995, 2015),
                ('Football', 'Miami Dolphins', 'miami dolphins', 'NFL_20', 1966, NULL),
                ('Football', 'Minnesota Vikings', 'minnesota vikings', 'NFL_21', 1961, NULL),
                ('Football', 'New England Patriots', 'new england patriots', 'NFL_22', 1971, NULL),
                ('Football', 'Boston Patriots', 'boston patriots', 'NFL_22', 1960, 1970),
                ('Football', 'New Orleans Saints', 'new orleans saints', 'NFL_23', 1967, NULL),
                ('Football', 'New York Giants', 'new york giants', 'NFL_24', 1925, NULL),
                ('Football', 'New York Jets', 'new york jets', 'NFL_25', 1963, NULL),
                ('Football', 'Philadelphia Eagles', 'philadelphia eagles', 'NFL_26', 1933, NULL),
                ('Football', 'Pittsburgh Steelers', 'pittsburgh steelers', 'NFL_27', 1940, NULL),
                ('Football', 'San Francisco 49ers', 'san francisco 49ers', 'NFL_28', 1946, NULL),
                ('Football', 'Seattle Seahawks', 'seattle seahawks', 'NFL_29', 1976, NULL),
                ('Football', 'Tampa Bay Buccaneers', 'tampa bay buccaneers', 'NFL_30', 1976, NULL),
                ('Football', 'Tennessee Titans', 'tennessee titans', 'NFL_31', 1999, NULL),
                ('Football', 'Tennessee Oilers', 'tennessee oilers', 'NFL_31', 1997, 1998),
                ('Football', 'Houston Oilers', 'houston oilers', 'NFL_31', 1960, 1996),
                ('Football', 'Washington Commanders', 'washington commanders', 'NFL_32', 2022, NULL),
                ('Football', 'Washington Football Team', 'washington football team', 'NFL_32', 2020, 2021),
                ('Football', 'Washington Redskins', 'washington redskins', 'NFL_32', 1937, 2019),
                ('Football', 'Alabama Crimson Tide', 'alabama crimson tide', NULL, NULL, NULL),
                ('Football', 'Boise State Broncos', 'boise state broncos', NULL, NULL, NULL),
                ('Football', 'BYU Cougars', 'byu cougars', NULL, NULL, NULL),
                ('Football', 'Florida Gators', 'florida gators', NULL, NULL, NULL),
                ('Football', 'Florida State Seminoles', 'florida state seminoles', NULL, NULL, NULL),
                ('Football', 'Georgia Bulldogs', 'georgia bulldogs', NULL, NULL, NULL),
                ('Football', 'Iowa Hawkeyes', 'iowa hawkeyes', NULL, NULL, NULL),
                ('Football', 'Kentucky Wildcats', 'kentucky wildcats', NULL, NULL, NULL),
                ('Football', 'Louisville Cardinals', 'louisville cardinals', NULL, NULL, NULL),
                ('Football', 'LSU Tigers', 'lsu tigers', NULL, NULL, NULL),
                ('Football', 'Maryland Terrapins', 'maryland terrapins', NULL, NULL, NULL),
                ('Football', 'Michigan Wolverines', 'michigan wolverines', NULL, NULL, NULL),
                ('Football', 'North Carolina Tar Heels', 'north carolina tar heels', NULL, NULL, NULL),
                ('Football', 'Notre Dame Fighting Irish', 'notre dame fighting irish', NULL, NULL, NULL),
                ('Football', 'Ohio State Buckeyes', 'ohio state buckeyes', NULL, NULL, NULL),
                ('Football', 'Oregon Ducks', 'oregon ducks', NULL, NULL, NULL),
                ('Football', 'Penn State Nittany Lions', 'penn state nittany lions', NULL, NULL, NULL),
                ('Football', 'Rice Owls', 'rice owls', NULL, NULL, NULL),
                ('Football', 'South Carolina Gamecocks', 'south carolina gamecocks', NULL, NULL, NULL),
                ('Football', 'TCU Horned Frogs', 'tcu horned frogs', NULL, NULL, NULL),
                ('Football', 'Tennessee Volunteers', 'tennessee volunteers', NULL, NULL, NULL),
                ('Football', 'Texas Longhorns', 'texas longhorns', NULL, NULL, NULL),
                ('Football', 'Tulane Green Wave', 'tulane green wave', NULL, NULL, NULL),
                ('Football', 'UCLA Bruins', 'ucla bruins', NULL, NULL, NULL),
                ('Football', 'USC Trojans', 'usc trojans', NULL, NULL, NULL),
                ('Football', 'Washington Huskies', 'washington huskies', NULL, NULL, NULL),
                ('Football', 'Western Kentucky Hilltoppers', 'western kentucky hilltoppers', NULL, NULL, NULL),
                ('Football', 'Wisconsin Badgers', 'wisconsin badgers', NULL, NULL, NULL)
            ON CONFLICT (sport, normalized_name) DO UPDATE
                SET franchise_code = COALESCE(%I.teams.franchise_code, EXCLUDED.franchise_code),
                    era_start_year = COALESCE(%I.teams.era_start_year, EXCLUDED.era_start_year),
                    era_end_year   = COALESCE(%I.teams.era_end_year, EXCLUDED.era_end_year)
        $sql$, target_schema, target_schema, target_schema, target_schema);

        EXECUTE format($sql$
            INSERT INTO %I.team_aliases (sport, alias_normalized, team_id)
            SELECT 'Football', v.alias_norm, t.id
            FROM (VALUES
                ('la rams', 'los angeles rams'),
                ('la chargers', 'los angeles chargers'),
                ('ny giants', 'new york giants'),
                ('ny jets', 'new york jets'),
                ('sf 49ers', 'san francisco 49ers'),
                ('gb packers', 'green bay packers'),
                ('kc chiefs', 'kansas city chiefs'),
                ('ne patriots', 'new england patriots'),
                ('no saints', 'new orleans saints'),
                ('tb buccaneers', 'tampa bay buccaneers'),
                ('lv raiders', 'las vegas raiders'),
                ('jax jaguars', 'jacksonville jaguars')
            ) AS v(alias_norm, canonical_norm)
            JOIN %I.teams t
              ON t.sport = 'Football'
             AND t.normalized_name = v.canonical_norm
            ON CONFLICT (sport, alias_normalized) DO NOTHING
        $sql$, target_schema, target_schema);
    END LOOP;
END $$;
