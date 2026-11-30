"""
Olostep Supabase System-of-Memory Loader (Day 2, Session 2)
-----------------------------------------------------------
Loads Clay-enriched Day 1 accounts (data/olostep_day1_clay_enriched.csv)
and live Olostep batch proof (data/olostep_proof_results.json) into Supabase
using idempotent REST UPSERTs (zero extra SDK installs required).

Guardrails enforced:
  1. Idempotent upsert on accounts(clean_domain) -> re-running never creates duplicates
  2. Dead-letter isolation -> missing domains & failed scrapes land in failed_urls
  3. Data provenance -> preserves signal_url + verified_at on every account
  4. Zero PII printed or committed -> reads credentials strictly from local .env

Usage:
  Add SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY to D:\\olostep\\.env
  python scripts/supabase_loader.py
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

DOMAIN_PATCHES = {
    "sitefire.yc": ("sitefire.ai", "https://sitefire.ai"),
    "thirdchair.yc": ("usethirdchair.com", "https://usethirdchair.com"),
    "recoupable-app.github": ("recoupable.com", "https://recoupable.com"),
}


def sb_headers(upsert: bool = True) -> dict:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError(
            "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in your .env file."
        )
    hdrs = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    if upsert:
        hdrs["Prefer"] = "resolution=merge-duplicates,return=minimal"
    return hdrs


def clean_str(val) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() == "nan":
        return None
    return s


def parse_fit_score(raw) -> int | None:
    s = clean_str(raw)
    if not s:
        return None
    if s.isdigit():
        return int(s)
    try:
        parsed = json.loads(s)
        if isinstance(parsed, dict) and "Score" in parsed:
            return int(parsed["Score"])
    except Exception:
        pass
    return None


def route_account(tier: str, clean_domain: str, website: str | None, final_email: str | None) -> tuple[str, bool]:
    if "Tier 3" in tier or "Anti-ICP" in tier:
        return "Skip (Disqualified)", False
    if not website or "unverified" in clean_domain:
        return "Needs Manual Domain Review", False
    if final_email:
        return "Email + LinkedIn", True
    return "LinkedIn DM Only", True


def load_proof_lookup(proof_path: Path) -> tuple[dict, list[dict], str | None]:
    if not proof_path.exists():
        return {}, [], None
    data = json.loads(proof_path.read_text(encoding="utf-8"))
    batch = data.get("batch_results") or {}
    batch_id = batch.get("batch_id")
    by_domain = {}
    for item in batch.get("completed", []):
        dom = str(item.get("custom_id", "")).strip().lower()
        if dom:
            by_domain[dom] = item
    failed_items = batch.get("failed_dead_letter", [])
    return by_domain, failed_items, batch_id


def upsert_rows(table: str, rows: list[dict], on_conflict: str) -> None:
    if not rows:
        return
    url = f"{SUPABASE_URL}/rest/v1/{table}?on_conflict={on_conflict}"
    resp = requests.post(url, headers=sb_headers(upsert=True), json=rows, timeout=30)
    if resp.status_code not in (200, 201, 204):
        raise RuntimeError(f"Supabase upsert to {table} failed ({resp.status_code}): {resp.text[:400]}")


def fetch_count(table: str) -> int:
    url = f"{SUPABASE_URL}/rest/v1/{table}?select=id"
    hdrs = sb_headers(upsert=False)
    hdrs["Prefer"] = "count=exact"
    resp = requests.get(url, headers=hdrs, timeout=30)
    if resp.status_code not in (200, 206):
        raise RuntimeError(f"Count query on {table} failed ({resp.status_code}): {resp.text[:300]}")
    content_range = resp.headers.get("Content-Range", "0/0")
    return int(content_range.split("/")[-1])


def main():
    csv_path = Path("data/olostep_day1_clay_enriched.csv")
    proof_path = Path("data/olostep_proof_results.json")

    if not csv_path.exists():
        raise FileNotFoundError(f"Missing {csv_path}. Confirm your Clay CSV is in data/.")

    df = pd.read_csv(csv_path)
    proof_by_domain, batch_failed, batch_id = load_proof_lookup(proof_path)
    now_iso = datetime.now(timezone.utc).isoformat()

    account_rows = []
    dead_letter_rows = []
    seen_domains = set()

    for _, row in df.iterrows():
        raw_dom = (clean_str(row.get("clean_domain")) or "").lower()
        website = clean_str(row.get("website"))

        if raw_dom in DOMAIN_PATCHES:
            raw_dom, website = DOMAIN_PATCHES[raw_dom]

        company_name = clean_str(row.get("company_name")) or "Unknown"
        tier = clean_str(row.get("gtm_tier")) or "Unclassified"
        final_email = clean_str(row.get("Final_Email"))

        if not raw_dom or "unverified" in raw_dom or not website:
            dl_dom = raw_dom or f"{company_name.lower().replace(' ', '-')}.unverified"
            dead_letter_rows.append({
                "clean_domain": dl_dom,
                "company_name": company_name,
                "url": website,
                "reason": "missing_or_unverified_domain",
                "source_stage": "routing_guardrail",
            })
            continue

        if raw_dom in seen_domains:
            continue
        seen_domains.add(raw_dom)

        channel, crm_eligible = route_account(tier, raw_dom, website, final_email)
        proof = proof_by_domain.get(raw_dom, {})

        account_rows.append({
            "clean_domain": raw_dom,
            "company_name": company_name,
            "website": website,
            "gtm_tier": tier,
            "vertical": clean_str(row.get("vertical")),
            "source_channel": clean_str(row.get("source_channel")),
            "funding_stage": clean_str(row.get("funding_stage")),
            "verified_stack_or_trigger": clean_str(row.get("verified_stack_or_trigger")),
            "value_lever": clean_str(row.get("value_lever")),
            "why_yes_or_no": clean_str(row.get("why_yes_or_no")),
            "product_summary": clean_str(row.get("product_summary")),
            "signal_url": clean_str(row.get("signal_url")),
            "verified_at": now_iso,
            "contact_name": clean_str(row.get("contact_name")),
            "contact_title": clean_str(row.get("contact_title")),
            "linkedin_url": clean_str(row.get("linkedin_url")),
            "final_email": final_email,
            "buyer_fit_score": parse_fit_score(row.get("Buyer Fit Score")),
            "outreach_channel": channel,
            "crm_eligible": crm_eligible,
            "olostep_batch_id": batch_id if proof else None,
            "olostep_markdown_chars": proof.get("markdown_chars") if proof else None,
            "olostep_markdown_preview": proof.get("markdown_preview") if proof else None,
            "updated_at": now_iso,
        })

    for item in batch_failed:
        dead_letter_rows.append({
            "clean_domain": str(item.get("custom_id", "unknown")).lower(),
            "company_name": None,
            "url": item.get("url"),
            "reason": str(item.get("error", "olostep_batch_failed")),
            "source_stage": "olostep_batch",
        })

    print(f"Upserting {len(account_rows)} valid-domain accounts into Supabase...")
    upsert_rows("accounts", account_rows, on_conflict="clean_domain")

    print(f"Upserting {len(dead_letter_rows)} dead-letter rows into failed_urls...")
    upsert_rows("failed_urls", dead_letter_rows, on_conflict="clean_domain,reason")

    total_accounts = fetch_count("accounts")
    total_failed = fetch_count("failed_urls")
    crm_ready = fetch_count("v_crm_ready_accounts")

    print("\n=== Supabase System of Memory Verified ===")
    print(f"  accounts table        : {total_accounts} rows (idempotent on clean_domain)")
    print(f"  failed_urls table     : {total_failed} rows (dead-letter queue)")
    print(f"  v_crm_ready_accounts  : {crm_ready} rows (CRM-eligible & 45-day cooldown clear)")
    print("\nTip: Re-run `python scripts/supabase_loader.py` right now to prove idempotency (counts stay identical!).")


if __name__ == "__main__":
    main()