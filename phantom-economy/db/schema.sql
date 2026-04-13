-- phantom_economy schema
-- PostgreSQL — run via: psql $DATABASE_URL -f schema.sql
-- Or use Prisma: npx prisma db push

-- ─────────────────────────────────────────────
-- LEADS
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS leads (
    id              SERIAL PRIMARY KEY,
    business_name   TEXT NOT NULL,
    owner_name      TEXT,
    email           TEXT,
    phone           TEXT,
    website         TEXT,
    vertical        TEXT NOT NULL,        -- 'hvac' | 'dental' | 'real_estate' | 'legal' | etc.
    city            TEXT,
    state           TEXT,
    review_count    INT DEFAULT 0,
    has_booking     BOOLEAN DEFAULT FALSE,
    has_chatbot     BOOLEAN DEFAULT FALSE,
    pain_score      INT DEFAULT 0,        -- 0-100, higher = better prospect
    source          TEXT,                 -- 'firecrawl' | 'google_maps' | 'manual'
    status          TEXT DEFAULT 'raw',   -- 'raw' | 'qualified' | 'contacted' | 'replied' | 'booked' | 'closed' | 'dead'
    assigned_agent  TEXT,
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_leads_biz_city ON leads(business_name, city);
CREATE INDEX IF NOT EXISTS idx_leads_status    ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_vertical  ON leads(vertical);
CREATE INDEX IF NOT EXISTS idx_leads_pain_score ON leads(pain_score DESC);

-- ─────────────────────────────────────────────
-- OUTREACH
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS outreach_sequences (
    id              SERIAL PRIMARY KEY,
    lead_id         INT REFERENCES leads(id) ON DELETE CASCADE,
    sequence_type   TEXT NOT NULL,        -- 'cold_email' | 'follow_up' | 'breakup'
    step_number     INT NOT NULL DEFAULT 1,
    subject         TEXT,
    body            TEXT,
    sent_at         TIMESTAMPTZ,
    opened_at       TIMESTAMPTZ,
    clicked_at      TIMESTAMPTZ,
    replied_at      TIMESTAMPTZ,
    status          TEXT DEFAULT 'pending', -- 'pending' | 'sent' | 'opened' | 'clicked' | 'replied' | 'bounced'
    resend_email_id TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_outreach_lead_id  ON outreach_sequences(lead_id);
CREATE INDEX IF NOT EXISTS idx_outreach_status   ON outreach_sequences(status);
CREATE INDEX IF NOT EXISTS idx_outreach_sent_at  ON outreach_sequences(sent_at);

-- ─────────────────────────────────────────────
-- CONTENT
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS content_pieces (
    id              SERIAL PRIMARY KEY,
    title           TEXT NOT NULL,
    slug            TEXT UNIQUE,
    content_type    TEXT NOT NULL,        -- 'seo_article' | 'social_post' | 'email' | 'landing_page'
    vertical        TEXT,
    target_keyword  TEXT,
    word_count      INT,
    body            TEXT,
    meta_description TEXT,
    status          TEXT DEFAULT 'draft', -- 'draft' | 'published' | 'scheduled'
    platform        TEXT,                 -- 'blog' | 'twitter' | 'linkedin' | 'newsletter'
    published_url   TEXT,
    affiliate_links JSONB DEFAULT '[]',   -- [{anchor, url, program}]
    clicks          INT DEFAULT 0,
    conversions     INT DEFAULT 0,
    revenue_usd     NUMERIC(10,2) DEFAULT 0,
    published_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_content_status   ON content_pieces(status);
CREATE INDEX IF NOT EXISTS idx_content_type     ON content_pieces(content_type);
CREATE INDEX IF NOT EXISTS idx_content_vertical ON content_pieces(vertical);

-- ─────────────────────────────────────────────
-- CLIENTS (paying)
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS clients (
    id              SERIAL PRIMARY KEY,
    lead_id         INT REFERENCES leads(id),
    business_name   TEXT NOT NULL,
    contact_name    TEXT,
    email           TEXT NOT NULL,
    phone           TEXT,
    vertical        TEXT,
    plan            TEXT NOT NULL,        -- 'starter' | 'professional' | 'enterprise'
    mrr_usd         NUMERIC(10,2) NOT NULL,
    setup_fee_usd   NUMERIC(10,2) DEFAULT 0,
    stripe_customer_id TEXT,
    stripe_sub_id   TEXT,
    status          TEXT DEFAULT 'active', -- 'active' | 'churned' | 'paused'
    aria_phone      TEXT,                 -- VAPI assigned number
    nova_active     BOOLEAN DEFAULT FALSE,
    echo_active     BOOLEAN DEFAULT FALSE,
    onboarded_at    TIMESTAMPTZ DEFAULT NOW(),
    churned_at      TIMESTAMPTZ,
    notes           TEXT
);

CREATE INDEX IF NOT EXISTS idx_clients_status ON clients(status);
CREATE INDEX IF NOT EXISTS idx_clients_mrr    ON clients(mrr_usd DESC);

-- ─────────────────────────────────────────────
-- REVENUE EVENTS
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS revenue_events (
    id              SERIAL PRIMARY KEY,
    source          TEXT NOT NULL,        -- 'retainer' | 'setup_fee' | 'affiliate' | 'lead_sale'
    client_id       INT REFERENCES clients(id),
    content_id      INT REFERENCES content_pieces(id),
    amount_usd      NUMERIC(10,2) NOT NULL,
    description     TEXT,
    recorded_at     TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_revenue_source     ON revenue_events(source);
CREATE INDEX IF NOT EXISTS idx_revenue_recorded_at ON revenue_events(recorded_at DESC);

-- ─────────────────────────────────────────────
-- AGENT JOBS (task queue mirror for analytics)
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS agent_jobs (
    id              SERIAL PRIMARY KEY,
    agent           TEXT NOT NULL,        -- 'lead_gen' | 'content' | 'outreach' | 'analytics' | 'optimizer'
    job_type        TEXT NOT NULL,
    status          TEXT DEFAULT 'pending', -- 'pending' | 'running' | 'done' | 'failed'
    payload         JSONB DEFAULT '{}',
    result          JSONB,
    error           TEXT,
    started_at      TIMESTAMPTZ,
    finished_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_jobs_agent  ON agent_jobs(agent);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON agent_jobs(status);

-- ─────────────────────────────────────────────
-- DAILY SNAPSHOTS (for revenue chart)
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS daily_snapshots (
    id              SERIAL PRIMARY KEY,
    date            DATE UNIQUE NOT NULL,
    mrr_usd         NUMERIC(10,2) DEFAULT 0,
    new_leads       INT DEFAULT 0,
    emails_sent     INT DEFAULT 0,
    replies         INT DEFAULT 0,
    new_clients     INT DEFAULT 0,
    churned_clients INT DEFAULT 0,
    affiliate_rev   NUMERIC(10,2) DEFAULT 0,
    content_pieces  INT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- RETRY / DEAD LETTER
-- ─────────────────────────────────────────────

ALTER TABLE agent_jobs ADD COLUMN IF NOT EXISTS attempt INT DEFAULT 0;

CREATE TABLE IF NOT EXISTS dead_letter_jobs (
    id              SERIAL PRIMARY KEY,
    original_job_id INT,
    agent           TEXT NOT NULL,
    job_type        TEXT NOT NULL,
    payload         JSONB DEFAULT '{}',
    error           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dlq_agent ON dead_letter_jobs(agent);
CREATE INDEX IF NOT EXISTS idx_dlq_created ON dead_letter_jobs(created_at DESC);
