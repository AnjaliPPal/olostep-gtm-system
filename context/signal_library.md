# Olostep GTM Signal Library & Context Layer

> **Single Source of Truth ("Company Brain")** — Read by all enrichment scripts, n8n workflows, and Day 3 outreach generators so no prompt or script ever hardcodes stale pricing, unverified claims, or excluded customers.
> **Last verified:** November 29, 2026 (live Olostep batch `batch_7xkefgd4zj7x`)

---

## 1. Olostep Verified Product & Pricing Facts

Use only these verified facts in account briefs and outreach copy. Never invent SLA numbers, hidden discounts, or unverified features.

| Capability / Tier | Verified Detail | Source |
| :--- | :--- | :--- |
| `/v1/scrapes` (Sync) | **1 credit per successful URL**, **0 credits on failed scrapes**; outputs clean Markdown/HTML/JSON. | [Olostep Scrapes Docs](https://docs.olostep.com/features/scrapes) |
| `/v1/batches` (Async) | Parallel bulk scraping (`items: [{"custom_id","url"}]`), cursor pagination (`status=completed\|failed`), `>6MB` `markdown_hosted_url` fallback. New accounts capped at 100 items/batch. | [Olostep Batches Docs](https://docs.olostep.com/features/batches) |
| `/v1/answers` | Web-grounded AI answers at **20 credits/query** (use selectively, never as default enrichment). | [Olostep Answers Docs](https://docs.olostep.com/features/answers) |
| `/v1/monitors` | Automated webpage change detection with webhook alerts. | [Olostep Monitors Docs](https://docs.olostep.com/features/monitors) |
| Ecosystem Integrations | Official [Olostep n8n Community Node](https://www.olostep.com/blog/automate-investment-research-olostep-n8n) and [Olostep Web Search MCP Server](https://www.olostep.com/blog/web-search-mcp) + CLI. | [Olostep Careers](https://www.olostep.com/careers) |
| Public Pricing | Free trial ($0 / 500 requests), Starter ($9), Standard ($99), Scale ($399 for 1M scrapes), Growth ($1,100), Growth+ ($3,500). | [Olostep Pricing](https://www.olostep.com/pricing) |

---

## 2. Hard Exclusion List (14 Known Olostep Customers & Partners)

**Rule:** Never enrich, push to HubSpot, or message any domain below. Every script and n8n workflow must block these deterministically before spending credits.

- `airops.com`
- `athenahq.ai`
- `tryprofound.com` / `profound.com`
- `podqi.com`
- `gumloop.com`
- `openmart.ai`
- `merchkit.com`
- `gedd.it`
- `zecento.com`
- `aurium.ai`
- `civilgrid.com`
- `plotsevents.com`
- `foundbase.io`
- `orthogonal.com`

---

## 3. Verified Buying Signals & Value Levers

Only attach a value lever to an account when a verified public signal supports it. Never claim you know a prospect's private internal stack unless verified via public repo, case study, or job description.

| Signal ID | Buying Trigger (What We Verify) | Verified Pain & Proof Source | Olostep Value Lever | Example Target Account |
| :--- | :--- | :--- | :--- | :--- |
| `SIG-01` | **Apify Stack + Nov 2026 Security Breach** (public `apify-client` dependency or public Apify case study) | [Apify Nov 9–10, 2026 breach](https://www.bleepingcomputer.com/news/security/apify-rotates-api-tokens-prompts-2fa-resets-after-breach/) forced API token rotations, proxy password resets, and 2FA resets ([SecurityWeek](https://www.securityweek.com/apify-confirms-customer-data-accessed-in-cyberattack/)). | **Public-web failover & vendor diversification** (pitch public-page scraping only; never claim to replace behind-login auth). | [Maven AGI](https://blog.apify.com/maven-agi-customer-support-case-study/), [Varg.ai](https://github.com/vargHQ) |
| `SIG-02` | **Firecrawl Stack & Unit-Cost Spike** (public `@mendable/firecrawl-js` or `firecrawl-py` in commercial repo) | [Firecrawl pricing](https://www.firecrawl.dev/pricing) charges 5 credits/page for JSON extraction and bills on 403/404s; builders report budget burn ([r/AI_Agents](https://www.reddit.com/r/AI_Agents/comments/1tjgsiq/research_agents_are_absolutely_murdering_my/)) and browser-per-page latency ([r/data](https://www.reddit.com/r/data/comments/1qlvi3f/firecrawl_spins_up_a_browser_for_every_page_i/)). | **Predictable 1-credit Markdown scraping** with 0 credits charged on failed requests ([Olostep Scrapes](https://docs.olostep.com/features/scrapes)). | [Comp AI](https://www.trycomp.ai/press/series-a) |
| `SIG-03` | **Scraping / Vendor-Selection Hiring + Fresh Funding** (live JD hiring for Playwright/Scrapy/vendor evaluation or new round) | Engineering teams burning $150K–$300K/yr headcount maintaining brittle scrapers or evaluating scraping vendors across millions of URLs. | **Managed async `/v1/batches` infrastructure** so engineers build core AI product instead of proxy maintenance. | [Third Chair](https://www.ycombinator.com/companies/third-chair/jobs/dFGsK43-senior-software-engineer-data-platform), [Sixtyfour](https://www.ycombinator.com/companies/sixtyfour/jobs/jJq0PD2-member-of-technical-staff), [Daptic](https://www.daptic.com/resource/daptic-raises-22m-from-canvas-ventures-ia-ventures-8vc-and-others-to-bring-compliance-into-product-development/) |
| `SIG-04` | **High-Volume E-Commerce / Marketplace Monitoring** (100+ marketplaces or fixed-price monitoring SaaS) | Legacy proxy providers charge for unsuccessful queries with unpredictable billing ([Bright Data Capterra reviews](https://www.capterra.com/p/208755/Bright-Data/reviews/)). | **Fixed unit economics** ($399/1M scrapes on [Scale](https://www.olostep.com/pricing), 0 cost on failed pages) matching fixed-price SaaS margins. | [Unvelar](https://dealroom.co/news/176097-unvelar-lands-backing-from-the-legaltech-fund-for-ai-anti-counterfeiting/), [PriceShape](https://thehub.io/startups/priceshape-as), [Peec AI](https://peec.ai/blog/we-raised-21m-series-a-to-help-brands-win-in-ai-search) |

---

## 4. Production Guardrails & Copy Rules (Zero-Lie Policy)

1. **Data Provenance Mandatory:** Every signal written to Supabase or HubSpot must carry `signal_url` (exact source URL) and `verified_at` (UTC timestamp). Never trust a static CSV figure if live Olostep scraping proves it changed (example: live batch `batch_7xkefgd4zj7x` caught Daptic's updated **$22M** funding banner, superseding an older $15M press snippet).
2. **Geo-Pinning Guardrail:** Live batch `batch_7xkefgd4zj7x` revealed that `mavenagi.com` auto-redirected to Simplified Chinese (`/zh-cn`) without a country parameter. Always pass `"country": "US"` on US/English SaaS target scrapes in production.
3. **Dead-Letter Isolation:** Any row with a missing/unverified domain (e.g., `Newtson Industries`) or a batch item returning `status=failed` routes to `failed_urls` — never to HubSpot, never to outreach.
4. **Outreach Tone & Anti-Spam Rules:**
   - Never use `"quick call?"`, `"15 minutes?"`, `"hope this finds you well"`, or fake flattery.
   - Never fabricate internal metrics, competitor spend, or unverified stack details.
   - Stage CAN-SPAM compliant plain-text drafts only; never send unapproved live emails in Olostep's name.
