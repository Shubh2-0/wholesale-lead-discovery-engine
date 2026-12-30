"""
Wholesale Lead Discovery Engine Wholesale Retailer Qualification & Fit Engine.

Scores a live-discovered retailer using ONLY facts that were actually confirmed
on their real website (a mailto: link, a tel: link, literal category keywords
found in fetched page text). Never awards points for, or writes narrative
about, anything that was not literally observed.
"""

from typing import Dict, Any, List


def evaluate_verified_fit(candidate: Dict[str, Any], facts: Dict[str, Any]) -> Dict[str, Any]:
    """
    Lightweight scoring for a freshly live-verified lead. This is deliberately
    capped well below the fully-vetted seeded accounts' scores, because a
    quick site crawl is not the same thing as a reviewed wholesale account.
    """
    score = 0
    breakdown = []

    if facts.get("wholesale_email"):
        score += 40
        breakdown.append("Confirmed wholesale/buying contact channel published on site")
    elif facts.get("general_email"):
        score += 20
        breakdown.append("Only a general contact email published; no dedicated wholesale channel found")
    else:
        breakdown.append("No contact email published on the pages checked")

    if facts.get("phone"):
        score += 15
        breakdown.append("Confirmed phone number published on site")

    category_signals = facts.get("category_signals") or []
    if category_signals:
        score += min(20, 5 * len(category_signals))
        breakdown.append(f"Women's RTW category keywords confirmed on site: {', '.join(category_signals)}")
    else:
        breakdown.append("No women's RTW category keywords detected on the pages checked")

    social_count = sum(1 for k in ("instagram", "tiktok", "facebook", "pinterest", "linkedin") if facts.get(k))
    if social_count:
        score += min(10, 3 * social_count)
        breakdown.append(f"{social_count} verified social channel link(s) found")

    # Capped at 75 (vs. the seeded accounts' 85-99 range) — a quick crawl is a
    # lead worth reviewing, not a fully qualified wholesale account.
    final_score = max(0, min(score, 75))

    if final_score >= 55:
        priority_tier = "Needs Manual Review: Strong Signal"
    elif final_score >= 30:
        priority_tier = "Needs Manual Review: Partial Signal"
    else:
        priority_tier = "Needs Manual Review: Low Signal"

    return {
        "fit_score": final_score,
        "priority_tier": priority_tier,
        "scoring_breakdown": breakdown,
    }


def build_verified_summary(store_name: str, checked_urls: List[str], wholesale_email: str,
                            general_email: str, category_signals: List[str]) -> Dict[str, str]:
    """
    Builds the 'why it fits' / 'compatibility' text from only the facts that
    were actually confirmed. No invented brand names, price ranges, or
    aesthetic claims.
    """
    urls_str = "; ".join(checked_urls[:3]) if checked_urls else "no reachable pages"

    if wholesale_email:
        contact_line = f"Confirmed wholesale contact: {wholesale_email}."
    elif general_email:
        contact_line = f"No dedicated wholesale channel published; general contact only: {general_email}."
    else:
        contact_line = "No email address was found published on the site."

    why_it_fits = (
        f"Live-verified from {urls_str} on the pages actually checked. {contact_line} "
        f"This is an unverified lead based only on what is publicly published at that URL — "
        f"it has not been reviewed by Wholesale Lead Discovery Engine staff. Confirm all details directly before outreach."
    )

    if category_signals:
        compat = (
            f"Category keywords literally found on the site: {', '.join(category_signals)}. "
            f"No brand roster or price range could be confirmed automatically — verify manually before pitching."
        )
    else:
        compat = "No specific category or brand information could be confirmed automatically — verify manually before pitching."

    return {
        "why_it_fits": why_it_fits,
        "potential_brand_compatibility": compat,
    }
