BEGIN;
DELETE FROM staging.checklist_ingestions
WHERE set_id IN (SELECT id FROM staging.sets WHERE year = 2026 AND manufacturer = 'Topps' AND manufacturer_set = 'Series 1');

DELETE FROM staging.set_parallels
WHERE set_id IN (SELECT id FROM staging.sets WHERE year = 2026 AND manufacturer = 'Topps' AND manufacturer_set = 'Series 1');

DELETE FROM staging.cards
WHERE set_id IN (SELECT id FROM staging.sets WHERE year = 2026 AND manufacturer = 'Topps' AND manufacturer_set = 'Series 1');

DELETE FROM staging.sets
WHERE year = 2026 AND manufacturer = 'Topps' AND manufacturer_set = 'Series 1';

COMMIT;
