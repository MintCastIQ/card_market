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
                ('Basketball', 'Atlanta Hawks', 'atlanta hawks', 'NBA_01', 1968, NULL),
                ('Basketball', 'St. Louis Hawks', 'st. louis hawks', 'NBA_01', 1955, 1968),
                ('Basketball', 'Boston Celtics', 'boston celtics', 'NBA_02', 1946, NULL),
                ('Basketball', 'Brooklyn Nets', 'brooklyn nets', 'NBA_03', 2012, NULL),
                ('Basketball', 'New Jersey Nets', 'new jersey nets', 'NBA_03', 1977, 2012),
                ('Basketball', 'Charlotte Hornets', 'charlotte hornets', 'NBA_04', 1988, NULL),
                ('Basketball', 'Charlotte Bobcats', 'charlotte bobcats', 'NBA_04', 2004, 2014),
                ('Basketball', 'Chicago Bulls', 'chicago bulls', 'NBA_05', 1966, NULL),
                ('Basketball', 'Cleveland Cavaliers', 'cleveland cavaliers', 'NBA_06', 1970, NULL),
                ('Basketball', 'Dallas Mavericks', 'dallas mavericks', 'NBA_07', 1980, NULL),
                ('Basketball', 'Denver Nuggets', 'denver nuggets', 'NBA_08', 1974, NULL),
                ('Basketball', 'Detroit Pistons', 'detroit pistons', 'NBA_09', 1957, NULL),
                ('Basketball', 'Golden State Warriors', 'golden state warriors', 'NBA_10', 1971, NULL),
                ('Basketball', 'San Francisco Warriors', 'san francisco warriors', 'NBA_10', 1962, 1971),
                ('Basketball', 'Philadelphia Warriors', 'philadelphia warriors', 'NBA_10', 1946, 1962),
                ('Basketball', 'Houston Rockets', 'houston rockets', 'NBA_11', 1971, NULL),
                ('Basketball', 'San Diego Rockets', 'san diego rockets', 'NBA_11', 1967, 1971),
                ('Basketball', 'Indiana Pacers', 'indiana pacers', 'NBA_12', 1967, NULL),
                ('Basketball', 'Los Angeles Clippers', 'los angeles clippers', 'NBA_13', 1984, NULL),
                ('Basketball', 'San Diego Clippers', 'san diego clippers', 'NBA_13', 1978, 1984),
                ('Basketball', 'Buffalo Braves', 'buffalo braves', 'NBA_13', 1970, 1978),
                ('Basketball', 'Los Angeles Lakers', 'los angeles lakers', 'NBA_14', 1960, NULL),
                ('Basketball', 'Minneapolis Lakers', 'minneapolis lakers', 'NBA_14', 1947, 1960),
                ('Basketball', 'Memphis Grizzlies', 'memphis grizzlies', 'NBA_15', 2001, NULL),
                ('Basketball', 'Vancouver Grizzlies', 'vancouver grizzlies', 'NBA_15', 1995, 2001),
                ('Basketball', 'Miami Heat', 'miami heat', 'NBA_16', 1988, NULL),
                ('Basketball', 'Milwaukee Bucks', 'milwaukee bucks', 'NBA_17', 1968, NULL),
                ('Basketball', 'Minnesota Timberwolves', 'minnesota timberwolves', 'NBA_18', 1989, NULL),
                ('Basketball', 'New Orleans Pelicans', 'new orleans pelicans', 'NBA_19', 2013, NULL),
                ('Basketball', 'New Orleans Hornets', 'new orleans hornets', 'NBA_19', 2002, 2013),
                ('Basketball', 'New York Knicks', 'new york knicks', 'NBA_20', 1946, NULL),
                ('Basketball', 'Oklahoma City Thunder', 'oklahoma city thunder', 'NBA_21', 2008, NULL),
                ('Basketball', 'Seattle SuperSonics', 'seattle supersonics', 'NBA_21', 1967, 2008),
                ('Basketball', 'Orlando Magic', 'orlando magic', 'NBA_22', 1989, NULL),
                ('Basketball', 'Philadelphia 76ers', 'philadelphia 76ers', 'NBA_23', 1963, NULL),
                ('Basketball', 'Syracuse Nationals', 'syracuse nationals', 'NBA_23', 1949, 1963),
                ('Basketball', 'Phoenix Suns', 'phoenix suns', 'NBA_24', 1968, NULL),
                ('Basketball', 'Portland Trail Blazers', 'portland trail blazers', 'NBA_25', 1970, NULL),
                ('Basketball', 'Sacramento Kings', 'sacramento kings', 'NBA_26', 1985, NULL),
                ('Basketball', 'Kansas City Kings', 'kansas city kings', 'NBA_26', 1975, 1985),
                ('Basketball', 'Cincinnati Royals', 'cincinnati royals', 'NBA_26', 1957, 1972),
                ('Basketball', 'San Antonio Spurs', 'san antonio spurs', 'NBA_27', 1973, NULL),
                ('Basketball', 'Toronto Raptors', 'toronto raptors', 'NBA_28', 1995, NULL),
                ('Basketball', 'Utah Jazz', 'utah jazz', 'NBA_29', 1979, NULL),
                ('Basketball', 'New Orleans Jazz', 'new orleans jazz', 'NBA_29', 1974, 1979),
                ('Basketball', 'Washington Wizards', 'washington wizards', 'NBA_30', 1997, NULL),
                ('Basketball', 'Washington Bullets', 'washington bullets', 'NBA_30', 1974, 1997)
            ON CONFLICT (sport, normalized_name) DO UPDATE
                SET franchise_code = COALESCE(%I.teams.franchise_code, EXCLUDED.franchise_code),
                    era_start_year = COALESCE(%I.teams.era_start_year, EXCLUDED.era_start_year),
                    era_end_year   = COALESCE(%I.teams.era_end_year, EXCLUDED.era_end_year)
        $sql$, target_schema, target_schema, target_schema, target_schema);

        EXECUTE format($sql$
            INSERT INTO %I.team_aliases (sport, alias_normalized, team_id)
            SELECT 'Basketball', v.alias_norm, t.id
            FROM (VALUES
                ('la lakers', 'los angeles lakers'),
                ('la clippers', 'los angeles clippers'),
                ('ny knicks', 'new york knicks'),
                ('gs warriors', 'golden state warriors'),
                ('okc thunder', 'oklahoma city thunder'),
                ('sa spurs', 'san antonio spurs'),
                ('no pelicans', 'new orleans pelicans'),
                ('philly 76ers', 'philadelphia 76ers')
            ) AS v(alias_norm, canonical_norm)
            JOIN %I.teams t
              ON t.sport = 'Basketball'
             AND t.normalized_name = v.canonical_norm
            ON CONFLICT (sport, alias_normalized) DO NOTHING
        $sql$, target_schema, target_schema);
    END LOOP;
END $$;
