-- ============================================================
-- MintCastIQ Card Universe Schema
-- ============================================================

-- ===========================
-- SETS TABLE
-- ===========================
CREATE TABLE sets (
    id SERIAL PRIMARY KEY,

    -- SPORTS FIELDS
    year INTEGER,
    manufacturer TEXT,
    manufacturer_set TEXT,
    subset TEXT,
    sport TEXT,

    -- TCG / OTHER FIELDS
    set_name TEXT,

    -- SHARED FIELDS
    game TEXT NOT NULL,
    card_type TEXT NOT NULL CHECK (card_type IN ('Sports','TCG','Other')),
    category TEXT NOT NULL, -- Base, Insert, Promo, Special
    checklist_source TEXT,

    -- GENERATED FINAL NAME
    mintcastiq_set_name TEXT GENERATED ALWAYS AS (
        CASE
            WHEN card_type = 'Sports'
                THEN year || ' ' || manufacturer || ' ' || manufacturer_set ||
                     COALESCE(' ' || subset, '') || ' (' || sport || ')'
            ELSE
                set_name || ' (' || game || ')'
        END
    ) STORED,

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ===========================
-- CARDS TABLE
-- ===========================
CREATE TABLE cards (
    id SERIAL PRIMARY KEY,
    set_id INTEGER NOT NULL REFERENCES sets(id) ON DELETE CASCADE,

    card_number TEXT NOT NULL,
    card_name TEXT NOT NULL,

    -- SPORTS FIELDS
    team TEXT,
    position TEXT,
    player_id INTEGER, -- future use

    -- SHARED FIELDS
    rookie_card BOOLEAN DEFAULT FALSE,
    rarity TEXT,
    language TEXT DEFAULT 'English',

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ===========================
-- VARIANTS (PARALLELS)
-- ===========================
CREATE TABLE variants (
    id SERIAL PRIMARY KEY,
    card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,

    variant_name TEXT NOT NULL, -- "Rainbow Foil", "Gold /2023", "Black Refractor 1/1"
    serial_numbered BOOLEAN DEFAULT FALSE,
    serial_max INTEGER, -- 2023 for Gold /2023, 1 for 1/1
    print_run INTEGER,
    exclusive_to TEXT, -- hobby, retail, jumbo, etc.

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ===========================
-- CHECKLIST INGESTION LOGS
-- ===========================
CREATE TABLE checklist_ingestions (
    id SERIAL PRIMARY KEY,
    set_id INTEGER REFERENCES sets(id),
    raw_source TEXT NOT NULL, -- file path or URL
    ai_model TEXT NOT NULL,
    ai_version TEXT,
    processed_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE ai_normalization_logs (
    id SERIAL PRIMARY KEY,
    ingestion_id INTEGER REFERENCES checklist_ingestions(id) ON DELETE CASCADE,
    field_name TEXT NOT NULL,
    original_value TEXT,
    normalized_value TEXT,
    confidence NUMERIC(5,4),
    created_at TIMESTAMP DEFAULT NOW()
);

-- ===========================
-- OPTIONAL METADATA TABLES
-- ===========================
CREATE TABLE rarities (
    id SERIAL PRIMARY KEY,
    rarity_name TEXT UNIQUE NOT NULL,
    description TEXT
);

CREATE TABLE languages (
    id SERIAL PRIMARY KEY,
    language_code TEXT UNIQUE NOT NULL,
    language_name TEXT NOT NULL
);

CREATE TABLE tags (
    id SERIAL PRIMARY KEY,
    tag_name TEXT UNIQUE NOT NULL
);

CREATE TABLE card_tags (
    card_id INTEGER REFERENCES cards(id) ON DELETE CASCADE,
    tag_id INTEGER REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (card_id, tag_id)
);

-- ===========================
-- SET-LEVEL PARALLELS
-- ===========================
CREATE TABLE public.set_parallels (
    id SERIAL PRIMARY KEY,
    set_id INTEGER NOT NULL REFERENCES public.sets(id) ON DELETE CASCADE,
    parallel_name TEXT NOT NULL,          -- e.g., "Green Flash Prizms", "Gold /50", "Black 1/1"
    serial_numbered BOOLEAN DEFAULT FALSE,
    serial_max INTEGER,                   -- 50 for Gold /50, 1 for 1/1
    print_run INTEGER,
    exclusive_to TEXT,                    -- hobby, retail, blaster, etc.
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (set_id, parallel_name)
);

CREATE INDEX idx_set_parallels_set_id ON public.set_parallels(set_id);
