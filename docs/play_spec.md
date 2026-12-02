# One-Page GTM Play Spec: Olostep Signal-to-Brief Proof Engine

> **Template Basis:** Adapted from the [GTM Engineering Handbook One-Page Play Spec](https://gtm-engineer-school.com/resources/gtme-handbook/templates/play-spec/).
> **Owner:** Anjali Pal | **Target Company:** [Olostep](https://www.google.com/search?q=https%3A%2F%2Fwww.olostep.com%2Fabout) | **Status:** Stages 1–5 Built & Verified; Sections 4–5 Production Design Spec (Dec 2, 2026)

## 1. Play Objective & Hypothesis

* **Goal:** Identify high-intent AI, compliance, and e-commerce engineering teams actively feeling web-scraping pain, run live [Olostep /v1/batches](https://www.google.com/search?q=https%3A%2F%2Fdocs.olostep.com%2Ffeatures%2Fbatches) proof on their domains, sync cooldown-cleared Account Briefs into HubSpot, and stage human-grade, QC-validated drafts so Olostep's team eliminates manual pre-outreach research.

* **Hypothesis:** Stage-matched, short peer outreach (target `<=50` words; hard QC cap `55` words) grounded in a **verified public buying trigger** (`Firecrawl repo`, `scraping JD`, `high-volume marketplace funding`, or `Apify failover`) + an offer to test the buyer's **own hard target URLs** outperforms generic AI-written pitches.

## 2. Architecture & Pipeline Stages `[Built & Verified]`

| Stage | Tool / File | Input → Output | Deterministic Guardrail |
| :--- | :--- | :--- | :--- |
| **1. Sourcing & Qualification** | Apollo + GitHub Code Search + Ashby/YC JDs → Clay (`data/olostep_day1_clay_enriched.csv`) | `42` accounts total. Clay email waterfall skipped `24` (`57.1%`: `11` active Tier 2 already had Apollo emails, `12` disqualified, `1` missing domain) and ran on `18` (`42.9%`), hitting `12/13` (`92.3%`) on eligible named contacts (`23/29 = 79.3%` overall CRM-eligible email coverage). | Hard-exclude 14 known Olostep customers; block Clay email waterfall when `Buyer Fit Score < 6` (`Potpie AI` scored `5`). |
| **2. Live Proof & Routing** | `scripts/olostep_proof_engine.py` ([Olostep /v1/batches](https://www.google.com/search?q=https%3A%2F%2Fdocs.olostep.com%2Ffeatures%2Fbatches)) | `42` rows → `29` CRM-eligible (`23` Email+LinkedIn before regional compliance filter, `6` LinkedIn DM Only), `12` Disqualified, `1` Dead-Letter (`Newtson Industries`). Live batch `batch_7xkefgd4zj7x`: **13/13 Tier 1 completed, 0 failed** (`13` credits). | Cursor pagination + `status=failed` dead-lettering + `>6MB` `markdown_hosted_url` fallback + `country: "US"` geo-pinning (caught `mavenagi.com` `/zh-cn` redirect live; confirmed Daptic's `$22M` total funding banner alongside its `$15M` Series A). |
| **3. System of Memory** | Supabase Postgres (`docs/supabase_schema.sql`, `scripts/supabase_loader.py`) | `41` valid accounts in `accounts`, `1` dead-letter in `failed_urls`, `29` cleared in `v_crm_ready_accounts` (identical across 2 live runs). | `UNIQUE(clean_domain)` idempotency ([Idempotency guide](https://gtm-engineer-school.com/resources/gtme-handbook/concepts/idempotency/)); **45-day outreach cooldown** SQL view (`outreach_log` test-verified before production). |
| **4. Orchestration & CRM Sync** | `scripts/hubspot_sync.py` + `.github/workflows/daily_gtm_sync.yml` → Free HubSpot (Service Key) | Deliberately cut Docker/n8n middleware for batch sync. Synced **Tier 1 first** (`--tier1` default: `13` companies + `9` linked contacts + 5-line AE briefs; `4` LinkedIn-only skipped cleanly; Run 2 = `0` created, `13` updated). Pass `--all` to sync all `29` CRM-eligible rows once Tier 2 is batch-scraped. | Upsert by `domain` & `email` (0 duplicates); `Newtson Industries` & disqualified rows never touch HubSpot. |
| **5. Two-Gate AI QC & Staged Drafts** | `scripts/qc_validator.py` reading `context/signal_library.md` (+ optional Claude `strict: true` hook) | Staged 2-email flipped-angle plain-text drafts ([Eric Nowoslawski 2026 Follow-Up Data](https://www.youtube.com/watch?v=UDNdgW5cMw0)) + bespoke HTML Account Proof Brief (`Comp AI`). | Hard-rejects excluded customers, `>55` words, em-dashes, `"quick call?"`, Email 1 URLs, stale pre-rebrand names (`DiploAI`), and missing opt-out footers. |

## 3. Routing Matrix `[Built & Verified on 42 Accounts]`

| Route | Count | Condition | Downstream Action |
| :--- | :---: | :--- | :--- |
| `Email + LinkedIn` | 23* | Tier 1/2 + valid domain + verified `Final_Email` (`11` Apollo + `12` Clay). *\*German-based B2B contacts (e.g., `Peec AI`, Berlin) override to `LinkedIn DM Only` under German UWG §7(2) unless US-based or prior opt-in exists.* | Upsert to Supabase + HubSpot; stage plain-text 2-email sequence + LinkedIn touch. |
| `LinkedIn DM Only` | 6 | Tier 1/2 + valid domain + blank email (`Varg.ai`, `Third Chair`, `PriceShape`, `Sitefire`, `Potpie AI`, etc.) | Upsert Company card only (no junk blank-email contact); route strictly to LinkedIn DM. |
| `Needs Manual Domain Review` | 1 | Missing/unverified domain (`Newtson Industries`) | Park in `failed_urls` dead-letter table; **0 Olostep credits spent**, blocked from HubSpot. |
| `Skip (Disqualified)` | 12 | `8` Tier 3 Cuts + `4` Anti-ICP Controls (`Ailoitte`, `Mango IT`, `Citrusbug`, `Torinit`) | Never scraped, never synced to HubSpot. |

## 4. 4-Branch Reply Handler, Regional Legal Scope & Deliverability `[Designed — Production Spec]`

| Incoming Event | Supabase (`outreach_log`) | HubSpot CRM Update | Next Action (Event-Driven Webhook) |
| :--- | :--- | :--- | :--- |
| **Positive Technical Reply** | `status = 'replied'` (halts follow-ups) | Lifecycle → `SQL / Opportunity` + log note | Real-time sequencer webhook (e.g., Smartlead/Instantly) pings founder/AE with Account Proof Brief + trial API key offer. |
| **"Not now / Q2"** | `status = 'replied'` + 90-day snooze tag | Create follow-up Task for 90 days out | Suppress outbound 90 days; watch careers page via [Olostep /v1/monitors](https://www.google.com/search?q=https%3A%2F%2Fdocs.olostep.com%2Ffeatures%2Fmonitors). |
| **Unsubscribe / "Stop"** | `status = 'opted_out'` (permanent block) | Mark Do Not Contact; stop all sequences | Zero further touches across Email or LinkedIn (legal + domain protection). |
| **Hard Bounce (550)** | `status = 'bounced'` + log `failed_urls` | Clear bad email; switch to `LinkedIn DM Only` | Pause play automatically if bounce rate exceeds `2%`. |

* **Regional Legal Scope (Recipient-Location Lookup):** Staged drafts are **never sent unapproved**. Because recipient location (not company HQ) governs commercial email law, production activation enriches `contact_country` and routes via an explicit country policy table: **US** (FTC CAN-SPAM: physical address + opt-out) → Email; **strict/consent regimes** (Germany UWG §7(2), Italy, Canada CASL, Australia Spam Act, and unverified EU countries) → **`LinkedIn DM Only`** unless prior/inferred consent and GDPR Art. 14/21 compliance are verified.
* **2026 Deliverability Floor (When Activated):** Secondary sending domains only (never primary `olostep.com`), SPF + 2048-bit DKIM + DMARC (RFC 9989) + valid forward-confirmed rDNS, **no automated peer-to-peer warmup pools** (reduces blocklist exposure such as Validity Heatwave), max `15–20` cold emails/day/inbox, plain text, open tracking OFF, zero links in Email 1.

## 5. Measurement, Scale Holdout & Expansion `[Designed — Production Spec]`

* **Pilot Stage (`22–23` eligible emails — Current):** Too small for statistically valid A/B holdouts or Google Postmaster Tools reporting. Measure qualitatively: founder/CTO technical replies, forwards to Engineering, and `0` bounces.
* **Production Scale (`>=600` cumulative sends per arm):** At typical 2–5% baseline reply rates, accumulate at least `~600` emails per variant before reading lift against a **20% Holdout Control Group** (changing only **1 variable at a time** — [GTM Engineering Handbook Ch. 18](https://gtm-engineer-school.com/resources/gtme-handbook/first-90-days/)). Trigger automated kill-switches if bounce rate `>2%`, Postmaster spam rate `>=0.10%` (once domain volume qualifies), opt-out rate `>2%`, or `failed_urls` `>15%`.
* **Operational SLAs (`Built & Verified`):** `0` duplicate HubSpot companies on re-runs; `0` disqualified or missing-domain rows in HubSpot; `45`-day `v_crm_ready_accounts` cooldown verified via Supabase SQL test.
* **Post-Sale Expansion Trigger (Week 1 Proposal):** Reuse the exact same Supabase + [Olostep /v1/monitors](https://www.google.com/search?q=https%3A%2F%2Fdocs.olostep.com%2Ffeatures%2Fmonitors) architecture to score self-serve trial signups and alert founders when Starter/Standard customers cross 80% monthly credit utilization ([GTM Engineering Handbook Ch. 10](https://gtm-engineer-school.com/resources/gtme-handbook/customer-renewal-expansion/)).