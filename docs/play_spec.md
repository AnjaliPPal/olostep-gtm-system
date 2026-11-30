# One-Page GTM Play Spec: Olostep Signal-to-Brief Proof Engine

> **Template Basis:** Adapted from the [GTM Engineering Handbook One-Page Play Spec](https://gtm-engineer-school.com/resources/gtme-handbook/templates/play-spec/).
> **Owner:** Anjali Pal | **Target Company:** [Olostep](https://www.olostep.com/about) | **Status:** Active Build (Day 2 — Nov 29, 2026)

---

## 1. Play Objective & Hypothesis

- **Goal:** Identify high-intent AI, compliance, and e-commerce engineering teams actively feeling web-scraping pain, run live [Olostep `/v1/batches`](https://docs.olostep.com/features/batches) proof on their domains, and deliver clean, cooldown-checked Account Briefs into HubSpot so Olostep's team spends 20 seconds reading instead of 15 minutes researching.
- **Hypothesis:** Outreach grounded in a **verified public buying trigger** (`Apify breach`, `Firecrawl repo`, `scraping JD`, or `high-volume marketplace funding`) + **live timestamped Olostep scrape proof** outperforms generic spray-and-pray scraping pitches.

---

## 2. Architecture & Pipeline Stages

| Stage | Tool / File | Input → Output | Deterministic Guardrail |
| :--- | :--- | :--- | :--- |
| **1. Sourcing & Qualification** | Apollo + GitHub Code Search + Ashby/YC JDs → Clay (`data/olostep_day1_clay_enriched.csv`) | `42` accounts scored & gated (`57.1%` blocked before email waterfall; `92.3%` email hit rate on eligible rows). | Hard-exclude 14 known Olostep customers; block `Buyer Fit Score < 6`. |
| **2. Live Proof & Routing** | `scripts/olostep_proof_engine.py` ([Olostep `/v1/batches`](https://docs.olostep.com/features/batches)) | `42` rows → `29` CRM-eligible (`23` Email+LinkedIn, `6` LinkedIn DM Only), `12` Disqualified, `1` Dead-Letter (`Newtson Industries`). Live batch `batch_7xkefgd4zj7x`: **13/13 Tier 1 completed, 0 failed**. | Cursor pagination + `status=failed` dead-lettering + `>6MB` `markdown_hosted_url` fallback + `country: "US"` geo-pinning. |
| **3. System of Memory** | Supabase Postgres (`accounts`, `outreach_log`, `failed_urls`) | Deduplicated accounts with `signal_url` & `verified_at` provenance. | `UNIQUE(clean_domain)` idempotency ([Idempotency guide](https://gtm-engineer-school.com/resources/gtme-handbook/concepts/idempotency/)); **45-day outreach cooldown** check. |
| **4. Orchestration & CRM Sync** | Local Docker n8n (`n8n/signal_to_brief.json`) + [Olostep `/v1/monitors`](https://docs.olostep.com/features/monitors) → Free HubSpot | Only cooldown-cleared Tier 1/2 accounts pushed as linked `Company → Contact` records with 5-line AE Account Brief. | Upsert by domain/email (zero duplicates); `Newtson Industries` & duplicate `mercator.ai` break-tested. |
| **5. QC & Staged Delivery** | Claude (`strict: true` JSON) + Python QC validator reading `context/signal_library.md` | Staged 3-touch CAN-SPAM plain-text drafts + bespoke HTML Account Proof Brief (`Comp AI`). | Hard-reject drafts with banned phrases (`"quick call?"`), invented claims, or missing `signal_url`. |

---

## 3. Routing Matrix (Verified on 42 Accounts)

| Route | Count | Condition | Downstream Action |
| :--- | :---: | :--- | :--- |
| `Email + LinkedIn` | 23 | Tier 1/2 + valid domain + verified `Final_Email` | Upsert to Supabase + HubSpot; generate staged email + LinkedIn DM drafts. |
| `LinkedIn DM Only` | 6 | Tier 1/2 + valid domain + blank email (e.g., `Varg.ai`, `Third Chair`, `PriceShape`, `Sitefire`) | Upsert to Supabase + HubSpot; route strictly to LinkedIn DM (never guess emails). |
| `Needs Manual Domain Review` | 1 | Missing/unverified domain (`Newtson Industries`) | Park in `failed_urls` dead-letter table; **0 Olostep credits spent**, blocked from HubSpot. |
| `Skip (Disqualified)` | 12 | `8` Tier 3 Cuts + `4` Anti-ICP Controls (`Ailoitte`, `Mango IT`, `Citrusbug`, `Torinit`) | Never scraped, never synced to HubSpot. |

---

## 4. Measurement, Holdout & Kill-Switch Criteria

- **Primary Metric:** Positive technical reply rate (target: founder/CTO asks for benchmark, API key, or sample output) vs. a **20% Holdout Control Group** (standard outbound without live Olostep proof, per [GTM Engineering Handbook Ch. 18](https://gtm-engineer-school.com/resources/gtme-handbook/first-90-days/)).
- **Operational SLAs:**
  - `0` duplicate HubSpot companies on re-runs (verified via `mercator.ai` break-test).
  - `0` disqualified or unverified-domain rows written to HubSpot (verified via `Newtson Industries` break-test).
  - `0` contacts messaged inside the 45-day `outreach_log` cooldown window.
- **Kill-Switch:** Pause play automatically if bounce rate exceeds `2%`, spam complaint rate exceeds `0.1%`, or `failed_urls` exceeds `15%` of a batch.
- **Post-Sale Expansion Trigger (Next Phase):** Reuse the exact same [Olostep `/v1/monitors`](https://docs.olostep.com/features/monitors) + Supabase architecture to detect existing Starter/Standard customers crossing 80% monthly credit utilization or adding new scraping job postings, alerting the founder for Scale/Growth expansion ([GTM Engineering Handbook Ch. 10](https://gtm-engineer-school.com/resources/gtme-handbook/customer-renewal-expansion/)).
