"""
Olostep Supabase -> HubSpot Idempotent CRM Sync (Day 2, Session 3)
------------------------------------------------------------------
Reads cooldown-cleared, CRM-eligible accounts from Supabase's
`v_crm_ready_accounts` view and upserts clean, linked
Company -> Contact records + a 5-line AE Account Brief into Free HubSpot.

Production Guardrails Built In:
  1. Reads ONLY `v_crm_ready_accounts` -> disqualified accounts (Tier 3 / Anti-ICP),
     dead-letter rows (Newtson Industries), and 45-day cooldown accounts NEVER enter HubSpot.
  2. Idempotent Company Upsert by `domain` -> re-running updates in place (0 duplicates).
  3. Idempotent Contact Upsert by `email` -> skips blank emails (LinkedIn DM Only) instead
     of creating junk contacts.
  4. Native v4 Default Association -> links every Contact cleanly to its Company card.

Usage:
  Add HUBSPOT_ACCESS_TOKEN=pat-... to D:\\olostep\\.env
  python scripts/hubspot_sync.py --tier1     # Sync all 13 live Tier 1 accounts (default)
  python scripts/hubspot_sync.py --all       # Sync all 29 CRM-ready accounts
"""

import argparse
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
HUBSPOT_TOKEN = os.getenv("HUBSPOT_ACCESS_TOKEN", "").strip()

HS_BASE = "https://api.hubapi.com"


def sb_headers() -> dict:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env")
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }


def hs_headers() -> dict:
    if not HUBSPOT_TOKEN:
        raise RuntimeError(
            "Missing HUBSPOT_ACCESS_TOKEN in .env. Create a free HubSpot Private App token and add it."
        )
    return {
        "Authorization": f"Bearer {HUBSPOT_TOKEN}",
        "Content-Type": "application/json",
    }


def fetch_crm_ready_accounts(tier1_only: bool = True) -> list[dict]:
    """Fetch cooldown-cleared, CRM-eligible rows from Supabase view."""
    url = f"{SUPABASE_URL}/rest/v1/v_crm_ready_accounts?select=*&order=gtm_tier.asc,company_name.asc"
    if tier1_only:
        url += "&gtm_tier=eq.Tier%201%20-%20Strike%20Now"
    resp = requests.get(url, headers=sb_headers(), timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"Supabase fetch failed ({resp.status_code}): {resp.text[:300]}")
    return resp.json()


def build_ae_brief(acc: dict) -> str:
    """Build a crisp 5-line AE Account Brief grounded in live Olostep proof + provenance."""
    score = acc.get("buyer_fit_score")
    score_txt = f"{score}/10" if score is not None else "Unscored (Apollo verified)"
    trigger = acc.get("verified_stack_or_trigger") or "Verified ICP fit"
    lever = acc.get("value_lever") or "Web-data infrastructure"
    chars = acc.get("olostep_markdown_chars")
    batch_id = acc.get("olostep_batch_id")
    proof_txt = (
        f"Scraped {chars:,} chars clean Markdown (Olostep batch {batch_id})"
        if chars and batch_id
        else "Queued for next Olostep batch scrape"
    )
    signal_url = acc.get("signal_url") or acc.get("website") or "N/A"

    lines = [
        f"1. Tier & Route: {acc.get('gtm_tier')} | {acc.get('outreach_channel')} | Fit: {score_txt}",
        f"2. Verified Trigger: {trigger}",
        f"3. Olostep Value Lever: {lever}",
        f"4. Live Olostep Proof: {proof_txt}",
        f"5. Signal Provenance: {signal_url}",
    ]
    return "\n".join(lines)


def search_hubspot_object(obj_type: str, prop: str, value: str) -> str | None:
    """Search HubSpot CRM v3 object by exact property match; return record ID or None."""
    url = f"{HS_BASE}/crm/v3/objects/{obj_type}/search"
    payload = {
        "filterGroups": [
            {"filters": [{"propertyName": prop, "operator": "EQ", "value": value}]}
        ],
        "limit": 1,
    }
    resp = requests.post(url, headers=hs_headers(), json=payload, timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"HubSpot search {obj_type} failed ({resp.status_code}): {resp.text[:300]}")
    results = resp.json().get("results", [])
    return results[0]["id"] if results else None


def upsert_company(acc: dict) -> tuple[str, str]:
    """Upsert HubSpot Company by clean_domain. Returns (company_id, 'created'|'updated')."""
    domain = acc["clean_domain"]
    props = {
        "name": acc["company_name"],
        "domain": domain,
        "website": acc.get("website") or f"https://{domain}",
        "description": build_ae_brief(acc),
    }

    existing_id = search_hubspot_object("companies", "domain", domain)
    if existing_id:
        resp = requests.patch(
            f"{HS_BASE}/crm/v3/objects/companies/{existing_id}",
            headers=hs_headers(),
            json={"properties": props},
            timeout=30,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Company update failed for {domain} ({resp.status_code}): {resp.text[:300]}")
        return existing_id, "updated"

    resp = requests.post(
        f"{HS_BASE}/crm/v3/objects/companies",
        headers=hs_headers(),
        json={"properties": props},
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Company create failed for {domain} ({resp.status_code}): {resp.text[:300]}")
    return resp.json()["id"], "created"


def split_name(full_name: str | None) -> tuple[str, str]:
    if not full_name:
        return "", ""
    parts = full_name.strip().split(None, 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


def upsert_contact(acc: dict) -> tuple[str | None, str]:
    """Upsert HubSpot Contact by verified email. Skips LinkedIn-only rows cleanly."""
    email = (acc.get("final_email") or "").strip().lower()
    if not email:
        return None, "skipped_linkedin_only"

    first, last = split_name(acc.get("contact_name"))
    props = {
        "email": email,
        "firstname": first,
        "lastname": last,
        "jobtitle": acc.get("contact_title") or "",
        "company": acc["company_name"],
    }

    existing_id = search_hubspot_object("contacts", "email", email)
    if existing_id:
        resp = requests.patch(
            f"{HS_BASE}/crm/v3/objects/contacts/{existing_id}",
            headers=hs_headers(),
            json={"properties": props},
            timeout=30,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Contact update failed for {email} ({resp.status_code}): {resp.text[:300]}")
        return existing_id, "updated"

    resp = requests.post(
        f"{HS_BASE}/crm/v3/objects/contacts",
        headers=hs_headers(),
        json={"properties": props},
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Contact create failed for {email} ({resp.status_code}): {resp.text[:300]}")
    return resp.json()["id"], "created"


def associate_contact_to_company(contact_id: str, company_id: str) -> None:
    """Link Contact -> Company using HubSpot v4 default association."""
    url = f"{HS_BASE}/crm/v4/objects/contacts/{contact_id}/associations/default/companies/{company_id}"
    resp = requests.put(url, headers=hs_headers(), timeout=30)
    if resp.status_code not in (200, 201, 204):
        raise RuntimeError(f"Association failed ({resp.status_code}): {resp.text[:300]}")


def main():
    parser = argparse.ArgumentParser(description="Idempotent Supabase -> HubSpot CRM Sync")
    parser.add_argument("--all", action="store_true", help="Sync all 29 CRM-ready accounts (default: Tier 1 only)")
    args = parser.parse_args()

    accounts = fetch_crm_ready_accounts(tier1_only=not args.all)
    scope_label = "all CRM-ready" if args.all else "Tier 1"
    print(f"Loaded {len(accounts)} cooldown-cleared {scope_label} accounts from Supabase...\n")

    stats = {
        "companies_created": 0,
        "companies_updated": 0,
        "contacts_created": 0,
        "contacts_updated": 0,
        "contacts_linked": 0,
        "linkedin_only_skipped": 0,
    }

    for acc in accounts:
        company_id, comp_action = upsert_company(acc)
        stats[f"companies_{comp_action}"] += 1

        contact_id, cont_action = upsert_contact(acc)
        if contact_id:
            stats[f"contacts_{cont_action}"] += 1
            associate_contact_to_company(contact_id, company_id)
            stats["contacts_linked"] += 1
            contact_note = f"Contact {cont_action} & linked ({acc['final_email']})"
        else:
            stats["linkedin_only_skipped"] += 1
            contact_note = "LinkedIn DM Only (no email contact created)"

        print(f"  [{comp_action.upper():7}] {acc['company_name']:<18} ({acc['clean_domain']}) -> {contact_note}")
        time.sleep(0.25)  # Respect HubSpot free-tier burst rate limits

    print("\n=== HubSpot CRM Sync Complete ===")
    for k, v in stats.items():
        print(f"  {k:<24}: {v}")
    print("\nTip: Re-run `python scripts/hubspot_sync.py` to prove 0 duplicates (all companies/contacts will show UPDATED).")


if __name__ == "__main__":
    main()