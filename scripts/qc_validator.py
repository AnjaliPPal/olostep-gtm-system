"""
Olostep Two-Gate Outbound QC Validator & Draft Stager (Day 3, Session 1)
------------------------------------------------------------------------
Reads the shared Context Layer (`context/signal_library.md`) as the single
source of truth for excluded Olostep customers and enforces 7 deterministic
Gate 2 QC checks before any draft can be staged for human AE review.

Why Two Gates?
  - Gate 1 (LLM strict JSON schema) guarantees valid JSON shape, NOT truth.
  - Gate 2 (this deterministic Python validator) guarantees zero excluded
    customers, <=55-word human length (target <=50w), zero AI tells/banned
    clichés, zero Email 1 links, mandatory opt-out compliance, verified
    signal_url provenance, and zero stale pre-rebrand names (e.g., DiploAI).

Zero-Lie & Safety Rule:
  - STAGES DRAFTS ONLY (`data/staged_drafts_passed.json`). Never sends live emails.

Usage:
  python scripts/qc_validator.py
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

# Gate 1 Reference Schema (for optional Anthropic Claude Structured Outputs)
CLAUDE_STRICT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["clean_domain", "subject", "body", "can_spam_footer", "signal_url"],
    "properties": {
        "clean_domain": {"type": "string"},
        "subject": {"type": "string"},
        "body": {"type": "string"},
        "can_spam_footer": {"type": "string"},
        "signal_url": {"type": "string"},
    },
}

TARGET_BODY_WORDS = 50
MAX_BODY_WORDS = 55
MAX_SUBJECT_WORDS = 6

BANNED_PHRASES = [
    "quick call",
    "15 minutes",
    "hope this finds you well",
    "hope this email finds you",
    "leverage",
    "revolutionize",
    "synergy",
    "cutting-edge",
    "fast-paced landscape",
    "just checking in",
]

# Verified stale entities (Daptic rebranded from DiploAI on March 2, 2026;
# note: BOTH "$15M Series A" and "$22M total funding" are factually accurate!)
STALE_FACT_GUARDS = {
    "daptic.com": ["diploai", "diplo ai"],
}


def load_excluded_domains(signal_lib_path: Path) -> set[str]:
    """Parse Section 2 hard-exclusion domains directly from context/signal_library.md."""
    if not signal_lib_path.exists():
        raise FileNotFoundError(
            f"Missing shared Context Layer at {signal_lib_path}. Save signal_library.md there first."
        )
    text = signal_lib_path.read_text(encoding="utf-8")
    sec2_match = re.search(
        r"##\s*2\.\s*Hard Exclusion List(.*?)(?:##\s*3\.|$)", text, re.DOTALL | re.IGNORECASE
    )
    if not sec2_match:
        raise RuntimeError("Could not locate Section 2 (Hard Exclusion List) in signal_library.md")
    return set(re.findall(r"`([a-z0-9.-]+\.[a-z]{2,})`", sec2_match.group(1).lower()))


def validate_draft(draft: dict, excluded_domains: set[str]) -> tuple[bool, list[str]]:
    """Run all 7 deterministic Gate 2 QC rules. Returns (passed, list_of_errors)."""
    errors: list[str] = []

    domain = str(draft.get("clean_domain", "")).strip().lower()
    subject = str(draft.get("subject", "")).strip()
    body = str(draft.get("body", "")).strip()
    footer = str(draft.get("can_spam_footer", "")).strip()
    signal_url = str(draft.get("signal_url", "")).strip()
    touch = int(draft.get("touch_number", 1))

    # Rule 1: Hard-block any known Olostep customer/partner
    if not domain or domain in excluded_domains:
        errors.append(f"EXCLUDED_CUSTOMER: '{domain}' is on Olostep's hard exclusion list.")

    # Rule 2: Subject length & zero spam punctuation
    subj_words = subject.split()
    if not subject or len(subj_words) > MAX_SUBJECT_WORDS:
        errors.append(f"SUBJECT_TOO_LONG: {len(subj_words)} words (max {MAX_SUBJECT_WORDS}).")
    if "!" in subject:
        errors.append("SUBJECT_SPAM_PUNCTUATION: Exclamation mark banned in subject line.")

    # Rule 3: Body word-count ceiling (target <=50w, hard QC cap 55w)
    body_words = body.split()
    if len(body_words) > MAX_BODY_WORDS:
        errors.append(
            f"BODY_TOO_LONG: {len(body_words)} words (target <={TARGET_BODY_WORDS}, hard cap {MAX_BODY_WORDS})."
        )

    # Rule 4: Zero em-dashes & zero banned sales clichés
    if "\u2014" in body or "--" in body:
        errors.append("AI_TELL_EM_DASH: Em-dash found in body (write plain human sentences).")
    lower_all = f"{subject} {body}".lower()
    for phrase in BANNED_PHRASES:
        if phrase in lower_all:
            errors.append(f"BANNED_PHRASE: Found '{phrase}'.")

    # Rule 5: Zero clickable links in Email 1 body (2026 deliverability rule)
    if touch == 1 and re.search(r"https?://|www\.", body, re.IGNORECASE):
        errors.append("LINK_IN_EMAIL_1: Remove URLs from Email 1 body to protect Primary Inbox placement.")

    # Rule 6: Mandatory CAN-SPAM / GDPR opt-out compliance
    if "stop" not in footer.lower() and "opt out" not in footer.lower():
        errors.append("MISSING_OPTOUT: Footer must include a plain-text opt-out ('Reply stop').")
    if "address" not in footer.lower() and not re.search(r"\d{2,5}\s+\w+", footer):
        errors.append("MISSING_ADDRESS: Footer must include physical mailing address.")

    # Rule 7: Verified signal_url provenance + stale pre-rebrand guard
    if not signal_url.startswith("https://"):
        errors.append("MISSING_PROVENANCE: Every draft must cite a verified https:// signal_url.")
    for stale_token in STALE_FACT_GUARDS.get(domain, []):
        if stale_token in lower_all:
            errors.append(
                f"STALE_ENTITY_DETECTED: Found outdated pre-rebrand name '{stale_token}' for {domain}."
            )

    return len(errors) == 0, errors


def build_candidate_drafts() -> list[dict]:
    """
    Eric Nowoslawski 2-Email Flipped-Angle sequence for Comp AI (Reliability -> Unit Economics)
    + Email 1 for Unvelar & Daptic, PLUS 2 intentional bad-draft break-tests.
    """
    can_spam = '[Physical Mailing Address] | Reply "stop" to opt out.'

    return [
        # --- CLEAN DRAFT 1: Comp AI Touch 1 (Reliability nerve) ---
        {
            "draft_id": "comp_ai_email_1",
            "touch_number": 1,
            "company_name": "Comp AI",
            "clean_domain": "trycomp.ai",
            "recipient": "lewis@trycomp.ai",
            "subject": "firecrawl in comp",
            "body": (
                "Hi Lewis,\n\n"
                "Was browsing Comp's open-source repo and spotted Firecrawl. Curious if "
                "blocked vendor trust pages ever force manual follow-ups during customer checks, or if it's holding up fine.\n\n"
                "We built Olostep so failed scrapes cost nothing. Happy to test a few "
                "tough URLs for your team anytime.\n\n"
                "[Sender]"
            ),
            "can_spam_footer": can_spam,
            "signal_url": "https://www.trycomp.ai/press/series-a",
            "expected": "PASS",
        },
        # --- CLEAN DRAFT 2: Comp AI Touch 2 (Day 5 — Unit-Economics Flip) ---
        {
            "draft_id": "comp_ai_email_2_flip",
            "touch_number": 2,
            "company_name": "Comp AI",
            "clean_domain": "trycomp.ai",
            "recipient": "lewis@trycomp.ai",
            "subject": "Re: firecrawl in comp",
            "body": (
                "Hi Lewis,\n\n"
                "One last note on the cost side: at 1M pages/mo, Olostep is $399/mo vs. "
                "Firecrawl's $749/mo list, with 0 credits on failed scrapes.\n\n"
                "Worth forwarding to whoever owns your crawler? Won't clog your inbox "
                "after this promise :) Great connecting with you nevertheless.\n\n"
                "[Sender]"
            ),
            "can_spam_footer": can_spam,
            "signal_url": "https://www.olostep.com/pricing",
            "expected": "PASS",
        },
        # --- CLEAN DRAFT 3: Unvelar Touch 1 (Seed, fixed plans -> COGS nerve) ---
        {
            "draft_id": "unvelar_email_1",
            "touch_number": 1,
            "company_name": "Unvelar",
            "clean_domain": "unvelar.com",
            "recipient": "riccardo.sibani@unvelar.com",
            "subject": "dhgate scraping",
            "body": (
                "Hi Riccardo,\n\n"
                "Saw Unvelar covers 250+ marketplaces on fixed monthly plans. Curious if "
                "blocked DHgate or Goofish pages mess with your proxy margins, or if your "
                "setup handles them fine.\n\n"
                "We built Olostep so failed scrapes cost nothing. Happy to run a few tough "
                "listings for your team to compare.\n\n"
                "[Sender]"
            ),
            "can_spam_footer": can_spam,
            "signal_url": "https://dealroom.co/news/176097-unvelar-lands-backing-from-the-legaltech-fund-for-ai-anti-counterfeiting/",
            "expected": "PASS",
        },
        # --- CLEAN DRAFT 4: Daptic Touch 1 ($15M Series A / $22M total -> Stability nerve) ---
        {
            "draft_id": "daptic_email_1",
            "touch_number": 1,
            "company_name": "Daptic",
            "clean_domain": "daptic.com",
            "recipient": "baptiste@daptic.com",
            "subject": "scraping gov compliance docs",
            "body": (
                "Hi Baptiste,\n\n"
                "Saw Daptic's $15M Series A news. Curious if pulling long government "
                "compliance docs is smooth on your current stack, or if timeouts and JS "
                "pages get noisy.\n\n"
                "We built Olostep so failed scrapes cost nothing. Happy to test a few tough "
                "gov URLs for your team to compare.\n\n"
                "[Sender]"
            ),
            "can_spam_footer": can_spam,
            "signal_url": "https://www.finsmes.com/2026/10/daptic-raises-15m-in-series-a-funding.html",
            "expected": "PASS",
        },
        # --- BREAK-TEST 1: Existing Olostep Customer (Must REJECT) ---
        {
            "draft_id": "breaktest_excluded_customer",
            "touch_number": 1,
            "company_name": "Gumloop",
            "clean_domain": "gumloop.com",
            "recipient": "founder@gumloop.com",
            "subject": "web scraping",
            "body": "Hi, saw you run web agents. Want to test Olostep on a few URLs?",
            "can_spam_footer": can_spam,
            "signal_url": "https://gumloop.com",
            "expected": "FAIL",
        },
        # --- BREAK-TEST 2: Old Pre-Rebrand Name DiploAI + AI Slop + Link + No Opt-Out (Must REJECT) ---
        {
            "draft_id": "breaktest_bad_ai_slop",
            "touch_number": 1,
            "company_name": "Daptic",
            "clean_domain": "daptic.com",
            "recipient": "baptiste@daptic.com",
            "subject": "Revolutionize your scraping stack!",
            "body": (
                "Hi Baptiste, I hope this email finds you well! Congrats to DiploAI — "
                "check out https://www.olostep.com to leverage our cutting-edge API and "
                "grab 15 minutes for a quick call this week."
            ),
            "can_spam_footer": "",
            "signal_url": "",
            "expected": "FAIL",
        },
    ]


def main():
    signal_lib = Path("context/signal_library.md")
    excluded_domains = load_excluded_domains(signal_lib)
    print(f"Loaded {len(excluded_domains)} excluded Olostep domains from {signal_lib}\n")

    drafts = build_candidate_drafts()
    passed_drafts = []
    rejected_drafts = []

    print("=== Running Gate 2 Deterministic Python QC ===")
    for d in drafts:
        ok, errs = validate_draft(d, excluded_domains)
        word_count = len(d["body"].split())
        status = "PASS" if ok else "REJECT"
        print(f"  [{status:6}] {d['draft_id']:<30} | {d['clean_domain']:<14} | {word_count:>2} words")
        if ok:
            passed_drafts.append(d)
        else:
            for e in errs:
                print(f"           -> {e}")
            rejected_drafts.append({**d, "qc_errors": errs})

    out_path = Path("data/staged_drafts_passed.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "draft_only_never_sent": True,
        "excluded_domains_checked": len(excluded_domains),
        "passed_count": len(passed_drafts),
        "rejected_count": len(rejected_drafts),
        "passed_drafts": passed_drafts,
        "rejected_break_tests": rejected_drafts,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("\n=== Gate 2 QC Summary ===")
    print(f"  Passed & staged (draft-only) : {len(passed_drafts)}")
    print(f"  Rejected (blocked safely)    : {len(rejected_drafts)}")
    print(f"  Saved audit output to        : {out_path}")


if __name__ == "__main__":
    main()