BEGIN;

ALTER TABLE public.checklist_ingestions
    ADD COLUMN IF NOT EXISTS content_hash TEXT,
    ADD COLUMN IF NOT EXISTS mintcastiq_set_name TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS idx_checklist_ingestions_content_hash
ON public.checklist_ingestions (content_hash)
WHERE content_hash IS NOT NULL;

COMMIT;
