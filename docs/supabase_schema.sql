-- ============================================================================
-- Olostep GTM System of Memory — Supabase Postgres Schema (Day 2, Session 2)
-- Paste into Supabase SQL Editor and click "Run". Safe to re-run (idempotent).
-- ============================================================================

-- 1. MASTER ACCOUNTS TABLE (Idempotent on clean_domain + Data Provenance)
CREATE TABLE IF NOT EXISTS public.accounts (
    id BIGSERIAL PRIMARY KEY,
    clean_domain TEXT UNIQUE NOT NULL,
    company_name TEXT NOT NULL,
    website TEXT,
    gtm_tier TEXT NOT NULL,
    vertical TEXT,
    source_channel TEXT,
    funding_stage TEXT,
    verified_stack_or_trigger TEXT,
    value_lever TEXT,
    why_yes_or_no TEXT,
    product_summary TEXT,
    signal_url TEXT,                          -- Data provenance: exact proof URL
    verified_at TIMESTAMPTZ DEFAULT NOW(),    -- Data provenance: when verified
    contact_name TEXT,
    contact_title TEXT,
    linkedin_url TEXT,
    final_email TEXT,
    buyer_fit_score INTEGER,
    outreach_channel TEXT NOT NULL,
    crm_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    olostep_batch_id TEXT,
    olostep_markdown_chars INTEGER,
    olostep_markdown_preview TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. OUTREACH LOG TABLE (Enforces 45-Day Cooldown Across All Channels)
CREATE TABLE IF NOT EXISTS public.outreach_log (
    id BIGSERIAL PRIMARY KEY,
    clean_domain TEXT NOT NULL REFERENCES public.accounts(clean_domain) ON DELETE CASCADE,
    contact_email TEXT,
    channel TEXT NOT NULL,                    -- 'email', 'linkedin_dm', 'loom'
    status TEXT NOT NULL DEFAULT 'staged',    -- 'staged', 'sent', 'replied', 'bounced'
    campaign_tag TEXT DEFAULT 'olostep_day2',
    sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_outreach_log_domain_sent
    ON public.outreach_log (clean_domain, sent_at DESC);

-- 3. DEAD-LETTER TABLE (Isolates Missing Domains & Failed Scrapes Safely)
CREATE TABLE IF NOT EXISTS public.failed_urls (
    id BIGSERIAL PRIMARY KEY,
    clean_domain TEXT NOT NULL,
    company_name TEXT,
    url TEXT,
    reason TEXT NOT NULL,
    source_stage TEXT NOT NULL,               -- 'routing_guardrail' or 'olostep_batch'
    resolved BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (clean_domain, reason)
);

-- 4. PRODUCTION VIEW FOR n8n -> HUBSPOT (CRM-Eligible + 45-Day Cooldown Cleared)
CREATE OR REPLACE VIEW public.v_crm_ready_accounts AS
SELECT a.*
FROM public.accounts a
WHERE a.crm_eligible = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM public.outreach_log o
      WHERE o.clean_domain = a.clean_domain
        AND o.status IN ('sent', 'replied', 'bounced')
        AND o.sent_at >= NOW() - INTERVAL '45 days'
  );