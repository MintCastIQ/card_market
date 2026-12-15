TRUNCATE
    staging.cards,
    staging.set_parallels,
    staging.checklist_ingestions,
    staging.sets,
    staging.team_aliases,
    staging.player_aliases,
    staging.card_players,
    staging.players,
    staging.teams
RESTART IDENTITY CASCADE;
