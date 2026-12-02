<img width="1280" height="640" alt="gif" src="https://github.com/user-attachments/assets/dc6883fe-7c87-4501-8638-6b792281590b" />
# Olostep Signal-to-Brief GTM System

Hi! I'm **Anjali Pal** (5.5 yrs software engineer). Instead of sending a resume for Olostep's GTM Engineer role, I built a small, working lead system on top of **Olostep's live API**.

**What problem it solves:** Olostep's team (~8 builders) shouldn't spend hours every week digging through GitHub repos, job boards, and funding news just to figure out which AI startups actually need web scraping — or accidentally emailing an existing customer twice. This system finds those companies, checks them with Olostep live, saves clean briefs in HubSpot, and double-checks every draft before a human ever hits send.



---

## How It Works (5 Simple Steps)

1. **Find 42 real non-customer AI startups:** Pulled from GitHub (`package.json` showing Firecrawl/Apify), Ashby scraping job posts, and YC. Hard-blocked all 14 known Olostep customers.
2. **Don't waste credits:** Before paying for Clay email lookups, a pre-filter skipped **57.1%** of rows (`24/42`: `11` already had verified emails, `12` didn't fit, `1` had no website). On eligible contacts, Clay hit **92.3%** (`79.3%` overall coverage across the 29 good accounts).
3. **Run Olostep live (`/v1/batches`):** Scraped all **13 Tier 1 startups** in one async batch (`batch_7xkefgd4zj7x` — 13/13 worked, 0 failed).
4. **Save cleanly with zero duplicates:** Stored everything in Supabase (with a 45-day cooldown so nobody gets spammed twice) and synced the 13 Tier 1 companies + 9 verified contacts into HubSpot with 5-line briefs. Running the sync twice created **0 duplicates**.
5. **Check every draft in Python before a human sees it:** `scripts/qc_validator.py` reads one shared rule file (`context/signal_library.md`) and automatically rejects existing customers, long emails (`>55` words), `"quick call?"`, links in Email 1, and outdated company names (`DiploAI`). **Nothing is ever auto-sent.**

---

## 3 Real Things That Broke in Live Data (And How I Fixed Them)

- **`mavenagi.com` loaded in Chinese:** Without pinning a country, Olostep's proxy exited outside the US and Maven's site redirected to `/zh-cn`. Logged a `"country": "US"` rule for US SaaS sites.
- **`Newtson Industries` had no website:** Instead of crashing the script or adding junk to HubSpot, it was parked safely in Supabase's `failed_urls` table at **0 credits spent**.
- **`Peec AI` is in Berlin:** Germany requires opt-in before B2B cold email (UWG §7(2)), so the play spec routes strict opt-in countries to **LinkedIn DM only**.

**One thing I cut on purpose:** I skipped Docker and n8n for the daily CRM sync. For an 8-engineer team, plain Python + free GitHub Actions is simpler, cheaper, and easier to read in Git.

---

## Honest Status: What's Built vs. What's Planned

- **Built & tested live:** Clay pre-gating (`42` accounts), live Olostep `/v1/batches` (`13/13`), Supabase memory (`41` accounts, `1` dead-letter, `29` CRM-ready), HubSpot sync (`13` companies, `0` duplicates), Python QC validator (`4` passed, `2` bad drafts caught), and one finished executive brief for Comp AI ([docs/comp\_ai\_proof\_brief.html](https://www.google.com/search?q=docs%2Fcomp_ai_proof_brief.html)).
- **Planned for production (documented in [docs/play\_spec.md](https://www.google.com/search?q=docs%2Fplay_spec.md)):** Automatic reply-handling webhooks, 2026 deliverability setup (secondary domains, no warmup pools), and A/B holdout testing once volume reaches `600+` sends per variant.

---

## Repo Map & How to Run It

```text
context/signal_library.md       -> Shared rules (pricing, 14 excluded customers, signals)
docs/play_spec.md               -> 1-page system blueprint (Built vs. Planned)
docs/comp_ai_proof_brief.html   -> Example finished AE brief for Comp AI (zero PII)
docs/supabase_schema.sql        -> Database tables + 45-day cooldown view
scripts/olostep_proof_engine.py -> Runs Olostep /v1/scrapes & /v1/batches
scripts/supabase_loader.py      -> Loads accounts into Supabase (safe to re-run)
scripts/hubspot_sync.py         -> Syncs Tier 1 briefs into HubSpot (0 duplicates)
scripts/qc_validator.py         -> Checks drafts & runs bad-draft break-tests
.github/workflows/              -> Free daily sync schedule
data/ & .env                    -> Gitignored (zero private emails or keys in GitHub)
```

```bash
pip install requests pandas python-dotenv
python scripts/olostep_proof_engine.py --mode batch
python scripts/supabase_loader.py
python scripts/hubspot_sync.py
python scripts/qc_validator.py
```
