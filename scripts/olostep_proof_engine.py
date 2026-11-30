"""
Olostep Signal-to-Brief Proof Engine (Day 2)
--------------------------------------------
Reads Clay-enriched Day 1 accounts (data/olostep_day1_clay_enriched.csv),
applies deterministic CRM & channel routing guardrails, and dogfoods
Olostep's live /v1/scrapes and /v1/batches APIs with production error handling:
  - Cursor pagination on /v1/batches/{id}/items
  - Separate status=failed dead-letter logging (batches still mark completed on partial failures)
  - >6MB size_exceeded fallback to markdown_hosted_url
  - Missing-domain & Anti-ICP/Tier-3 exclusion guardrails

Usage:
  pip install requests pandas python-dotenv
  python src/olostep_proof_engine.py --mode smoke   # Fast 3-URL test (~3 credits, ~15s)
  python src/olostep_proof_engine.py --mode batch   # Full async Tier 1 batch
"""

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

API_BASE = "https://api.olostep.com/v1"
API_KEY = os.getenv("OLOSTEP_API_KEY", "").strip()

DOMAIN_PATCHES = {
    "sitefire.yc": ("sitefire.ai", "https://sitefire.ai"),
    "thirdchair.yc": ("usethirdchair.com", "https://usethirdchair.com"),
    "recoupable-app.github": ("recoupable.com", "https://recoupable.com"),
}


def headers() -> dict:
    if not API_KEY:
        raise RuntimeError(
            "OLOSTEP_API_KEY is missing. Add OLOSTEP_API_KEY=your_key to your local .env file."
        )
    return {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }


def load_and_route_accounts(csv_path: Path) -> tuple[pd.DataFrame, list[dict]]:
    """Load Clay CSV, patch known domains, and assign deterministic outreach channels."""
    df = pd.read_csv(csv_path)
    issues = []

    def patch_row(row):
        dom = str(row.get("clean_domain", "") or "").strip().lower()
        if dom in DOMAIN_PATCHES:
            new_dom, new_web = DOMAIN_PATCHES[dom]
            row["clean_domain"] = new_dom
            row["website"] = new_web
        return row

    df = df.apply(patch_row, axis=1)

    channels = []
    crm_eligible = []

    for _, row in df.iterrows():
        tier = str(row.get("gtm_tier", ""))
        dom = str(row.get("clean_domain", "") or "").strip()
        web = str(row.get("website", "") or "").strip()
        final_email = str(row.get("Final_Email", "") or "").strip()
        if final_email.lower() == "nan":
            final_email = ""
        if web.lower() == "nan":
            web = ""

        # Guardrail 1: Never push Tier 3 Cuts or Anti-ICP Controls to CRM
        if "Tier 3" in tier or "Anti-ICP" in tier:
            channels.append("Skip (Disqualified)")
            crm_eligible.append(False)
            continue

        # Guardrail 2: Catch missing/unverified domains gracefully (no hallucination)
        if not web or "unverified" in dom:
            channels.append("Needs Manual Domain Review")
            crm_eligible.append(False)
            issues.append({
                "company_name": row.get("company_name"),
                "reason": "missing_or_unverified_domain",
                "clean_domain": dom,
            })
            continue

        # Guardrail 3: Route verified email vs LinkedIn-only to protect sender reputation
        if final_email:
            channels.append("Email + LinkedIn")
        else:
            channels.append("LinkedIn DM Only")
        crm_eligible.append(True)

    df["outreach_channel"] = channels
    df["crm_eligible"] = crm_eligible
    return df, issues


def scrape_single_url(url: str) -> dict:
    """Synchronous /v1/scrapes call (1 credit on success; 0 credits on failure)."""
    t0 = time.time()
    resp = requests.post(
        f"{API_BASE}/scrapes",
        headers=headers(),
        json={"url_to_scrape": url, "formats": ["markdown"]},
        timeout=90,
    )
    elapsed = round(time.time() - t0, 2)
    if resp.status_code != 200:
        return {
            "url": url,
            "status": "failed",
            "http_status": resp.status_code,
            "error": resp.text[:300],
            "elapsed_sec": elapsed,
        }
    data = resp.json()
    result = data.get("result", {})
    md = result.get("markdown_content") or ""
    return {
        "url": url,
        "scrape_id": data.get("id"),
        "status": "completed",
        "elapsed_sec": elapsed,
        "markdown_chars": len(md),
        "markdown_preview": md[:400].replace("\n", " "),
    }


def list_batch_items(batch_id: str, status_filter: str) -> list[dict]:
    """Paginate GET /v1/batches/{batch_id}/items using cursor."""
    collected = []
    cursor = None
    while True:
        params = {"status": status_filter, "limit": 50}
        if cursor:
            params["cursor"] = cursor
        resp = requests.get(
            f"{API_BASE}/batches/{batch_id}/items",
            headers=headers(),
            params=params,
            timeout=60,
        )
        resp.raise_for_status()
        payload = resp.json()
        items = payload.get("items", [])
        collected.extend(items)
        cursor = payload.get("cursor")
        if not cursor or not items:
            break
    return collected


def retrieve_item_markdown(retrieve_id: str) -> dict:
    """Fetch batch item content; handle >6MB size_exceeded via markdown_hosted_url."""
    resp = requests.get(
        f"{API_BASE}/retrieve",
        headers=headers(),
        params={"retrieve_id": retrieve_id, "formats": "markdown"},
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("size_exceeded") and data.get("markdown_hosted_url"):
        hosted = requests.get(data["markdown_hosted_url"], timeout=60)
        hosted.raise_for_status()
        md = hosted.text
        source = "markdown_hosted_url (size_exceeded fallback)"
    else:
        md = data.get("markdown_content") or ""
        source = "inline"
    return {
        "retrieve_id": retrieve_id,
        "size_exceeded": bool(data.get("size_exceeded", False)),
        "content_source": source,
        "markdown_chars": len(md),
        "markdown_preview": md[:400].replace("\n", " "),
    }


def run_batch(urls_with_ids: list[dict], poll_seconds: int = 10, max_wait_sec: int = 1800) -> dict:
    """Create async /v1/batches job, poll to completion, and collect completed + failed items."""
    create_resp = requests.post(
        f"{API_BASE}/batches",
        headers=headers(),
        json={"items": urls_with_ids},
        timeout=60,
    )
    create_resp.raise_for_status()
    batch = create_resp.json()
    batch_id = batch["id"]
    print(f"[Batch Created] id={batch_id} | urls={len(urls_with_ids)}")

    waited = 0
    while waited < max_wait_sec:
        info = requests.get(f"{API_BASE}/batches/{batch_id}", headers=headers(), timeout=60)
        info.raise_for_status()
        meta = info.json()
        status = meta.get("status")
        print(f"  Polling {batch_id}: status={status} ({meta.get('completed_urls')}/{meta.get('total_urls')})")
        if status == "completed":
            break
        if status == "failed":
            raise RuntimeError(f"Batch {batch_id} failed: {meta}")
        time.sleep(poll_seconds)
        waited += poll_seconds

    completed_items = list_batch_items(batch_id, "completed")
    failed_items = list_batch_items(batch_id, "failed")

    retrieved = []
    for item in completed_items:
        rid = item.get("retrieve_id")
        if rid:
            content = retrieve_item_markdown(rid)
            content["custom_id"] = item.get("custom_id")
            content["url"] = item.get("url")
            retrieved.append(content)

    return {
        "batch_id": batch_id,
        "completed_count": len(retrieved),
        "failed_count": len(failed_items),
        "completed": retrieved,
        "failed_dead_letter": failed_items,
    }


def main():
    parser = argparse.ArgumentParser(description="Olostep Day 2 Signal-to-Brief Proof Engine")
    parser.add_argument("--csv", default="data/olostep_day1_clay_enriched.csv", help="Input Clay CSV path")
    parser.add_argument("--mode", choices=["smoke", "batch"], default="smoke", help="smoke=3 URLs sync, batch=all Tier 1 async")
    parser.add_argument("--out", default="data/olostep_proof_results.json", help="Output JSON proof file")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV not found at {csv_path}. Save your Clay export there first.")

    df, routing_issues = load_and_route_accounts(csv_path)
    print("\n=== Deterministic Routing Summary ===")
    print(df["outreach_channel"].value_counts().to_string())

    tier1 = df[(df["gtm_tier"] == "Tier 1 - Strike Now") & (df["crm_eligible"])].copy()

    output = {
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "total_accounts": len(df),
        "crm_eligible_accounts": int(df["crm_eligible"].sum()),
        "routing_breakdown": df["outreach_channel"].value_counts().to_dict(),
        "routing_issues_dead_letter": routing_issues,
    }

    if args.mode == "smoke":
        sample = tier1.head(3)
        print(f"\n=== Running 3-URL Smoke Test (/v1/scrapes) ===")
        results = []
        for _, row in sample.iterrows():
            print(f"Scraping {row['company_name']} -> {row['website']} ...")
            res = scrape_single_url(row["website"])
            res["company_name"] = row["company_name"]
            res["clean_domain"] = row["clean_domain"]
            results.append(res)
            print(f"  -> {res['status']} | {res.get('markdown_chars', 0)} chars | {res['elapsed_sec']}s")
        output["smoke_results"] = results
    else:
        items = [
            {"custom_id": str(row["clean_domain"]), "url": str(row["website"])}
            for _, row in tier1.iterrows()
        ]
        print(f"\n=== Submitting Async Batch (/v1/batches) for {len(items)} Tier 1 Accounts ===")
        output["batch_results"] = run_batch(items)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nSaved live proof output to {out_path}")


if __name__ == "__main__":
    main()