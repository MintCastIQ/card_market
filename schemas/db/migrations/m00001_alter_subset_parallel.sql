ALTER TABLE public.checklist_ingestions
    ADD COLUMN IF NOT EXISTS content_hash TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS idx_checklist_ingestions_content_hash
ON public.checklist_ingestions (content_hash)
WHERE content_hash IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_sets_unique_release
ON public.sets (
    card_type,
    game,
    COALESCE(year, -1),
    COALESCE(manufacturer, ''),
    COALESCE(manufacturer_set, ''),
    COALESCE(subset, ''),
    COALESCE(set_name, '')
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_cards_unique_per_set
ON public.cards (set_id, card_number, card_name);

CREATE INDEX IF NOT EXISTS idx_set_parallels_set_id ON public.set_parallels(set_id);