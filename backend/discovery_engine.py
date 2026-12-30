"""
Live Discovery Engine for Wholesale Lead Discovery Engine.

Resolves a real official website for a search query and extracts ONLY contact
details that are literally published there (mailto: links, tel: links, visible
email text, and social links found in the page markup). This module never
guesses or pattern-generates a website, email, or phone number — if a fact
cannot be confirmed on a real fetched page, it is left blank rather than
invented, to avoid ever handing back a contact detail that could bounce or be
wrong.
"""

import asyncio
import re
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, unquote, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from .config import get_obscura_path, get_places_api_key, get_yelp_api_key
from .database import get_retailer_by_exact_name, save_new_retailer, search_retailers
from .qualification import build_verified_summary, evaluate_verified_fit

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}

SOCIAL_DOMAINS = ["instagram.com", "tiktok.com", "facebook.com", "pinterest.com", "linkedin.com"]

# Domains that are never the retailer's own official site, so a search-result
# link pointing here is skipped when resolving "the official website".
BLOCKED_RESULT_DOMAINS = SOCIAL_DOMAINS + [
    "yelp.com", "tripadvisor.com", "wikipedia.org", "youtube.com", "google.com",
    "maps.google.com", "opentable.com", "amazon.com", "reddit.com", "nytimes.com",
    "duckduckgo.com",
]

CANDIDATE_PATHS = [
    "", "/pages/wholesale", "/wholesale", "/pages/contact", "/contact",
    "/contact-us", "/pages/contact-us", "/pages/about", "/about",
]

EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9.-]+")
WHOLESALE_KEYWORDS = ["wholesale", "buying", "trade", "stockist", "b2b"]
PRESS_KEYWORDS = ["press", "media", "pr@"]
RTW_KEYWORDS = ["dress", "tailor", "blazer", "knit", "ready-to-wear", "rtw", "coat", "trouser", "shirt", "separates"]

# Used only in broad discovery (discover_many) to filter out results that
# don't fit the showroom' actual business: menswear-only stores, and single-brand
# flagship stores that don't buy wholesale from other designers at all.
WOMENSWEAR_SIGNAL_WORDS = ["women's", "womens", "dress", "skirt", "blouse"]
MENSWEAR_SIGNAL_WORDS = ["menswear", "men's clothing", "men's shop", "for him"]
MULTIBRAND_SIGNAL_WORDS = [
    "brands we carry", "our brands", "designers we carry", "shop by brand",
    "shop by designer", "multi-brand", "multibrand", "our designers", "carried brands",
]

# Yelp's price param takes comma-separated tiers 1-4 ($ to $$$$). Google
# Places (New) takes priceLevels enum values. Both are the vendor's own rough
# bucket, not a verified per-item price — always labeled as a hint, not a fact.
PRICE_TIER_YELP = {
    "under-150": "1",
    "150-300": "2,3",
    "300-500": "3,4",
    "500-plus": "4",
}
PRICE_TIER_PLACES = {
    "under-150": ["PRICE_LEVEL_INEXPENSIVE"],
    "150-300": ["PRICE_LEVEL_MODERATE"],
    "300-500": ["PRICE_LEVEL_MODERATE", "PRICE_LEVEL_EXPENSIVE"],
    "500-plus": ["PRICE_LEVEL_EXPENSIVE", "PRICE_LEVEL_VERY_EXPENSIVE"],
}
PRICE_TIER_LABELS = {
    "under-150": "under $150",
    "150-300": "$150–$300",
    "300-500": "$300–$500",
    "500-plus": "$500+",
}

# Phrases that mean "browse broadly" rather than "look up this one specific
# business" — these route to Places-based bulk discovery instead of trying
# (and failing) to resolve a single official website for the whole phrase.
BROAD_PHRASES = [
    "best boutique", "best women", "best womens", "women boutique", "womens boutique",
    "contemporary boutique", "all boutique", "top boutique", "boutiques",
]


def is_broad_query(query: str) -> bool:
    q = (query or "").strip().lower().replace("'", "").replace("’", "").replace("-", " ")
    if not q:
        return True
    return any(p in q for p in BROAD_PHRASES)


def _looks_like_domain(q: str) -> bool:
    q = q.strip().lower()
    return bool(re.match(r"^([\w-]+\.)+[a-z]{2,}(/.*)?$", q)) and " " not in q


def _normalize_url(q: str) -> str:
    q = q.strip()
    if not q.startswith("http"):
        q = "https://" + q
    return q


def resolve_official_domain(query: str) -> Optional[str]:
    """
    Finds the retailer's real official website. Returns None (never a guessed
    URL) if nothing confident can be resolved.
    """
    if not query:
        return None
    if _looks_like_domain(query):
        return _normalize_url(query)

    search_q = f"{query} official website new york boutique"
    try:
        with httpx.Client(headers=HEADERS, timeout=8.0, follow_redirects=True) as client:
            resp = client.get("https://html.duckduckgo.com/html/", params={"q": search_q})
            if resp.status_code != 200:
                return None
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.select("a.result__a"):
                href = a.get("href", "")
                target = href
                if "uddg=" in href:
                    parsed = urlparse(href)
                    qs = parse_qs(parsed.query)
                    if "uddg" in qs:
                        target = unquote(qs["uddg"][0])
                if not target.startswith("http"):
                    continue
                domain = urlparse(target).netloc.lower()
                if not domain or any(b in domain for b in BLOCKED_RESULT_DOMAINS):
                    continue
                return target
    except Exception:
        return None
    return None


# Markers that mean "this is a bot-challenge/interstitial page, not the real
# site" — a 200 status with this content must NOT be treated as a
# successfully checked page, or we'd silently misreport a blocked page as
# "verified, nothing found" instead of "couldn't be reached."
CHALLENGE_MARKERS = [
    "just a moment", "checking your browser", "enable javascript and cookies to continue",
    "cf-turnstile", "challenges.cloudflare.com", "attention required! | cloudflare",
    "verify you are human", "please stand by, while we are checking your browser",
]


def _looks_like_challenge_page(html: str) -> bool:
    lower = html[:4000].lower()
    return any(marker in lower for marker in CHALLENGE_MARKERS)


def _fetch_via_obscura(url: str, wait_seconds: Optional[int] = None) -> Optional[str]:
    """
    Fallback fetch through the local obscura stealth browser (bin/obscura/),
    for pages that reject plain HTTP requests. Returns None (never invented
    content) if the binary isn't present, the fetch fails, or the response is
    a bot-challenge interstitial rather than the real page — this only ever
    changes whether a real page can be reached, never what's read from it.
    """
    obscura_path = get_obscura_path()
    if not obscura_path:
        return None
    cmd = [obscura_path, "fetch", url, "--dump", "html", "--stealth", "--timeout", "15", "--quiet"]
    if wait_seconds:
        cmd += ["--wait", str(wait_seconds)]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=20 + (wait_seconds or 0),
        )
        html = result.stdout
        if result.returncode == 0 and html.strip() and not _looks_like_challenge_page(html):
            return html
    except Exception:
        pass
    return None


async def _fetch_via_crawl4ai_async(url: str) -> Optional[str]:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig

    browser_config = BrowserConfig(headless=True, verbose=False)
    run_config = CrawlerRunConfig(page_timeout=20000)
    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url=url, config=run_config)
        if result and result.success and result.html:
            return result.html
    return None


def _fetch_via_crawl4ai(url: str) -> Optional[str]:
    """
    Last-resort fallback using crawl4ai's real (stealth-patched) browser
    engine, for pages that beat both the plain request and obscura. Returns
    None (never invented content) if crawl4ai isn't installed, the fetch
    fails, or the response is a bot-challenge interstitial.
    """
    try:
        html = asyncio.run(asyncio.wait_for(_fetch_via_crawl4ai_async(url), timeout=45))
        if html and not _looks_like_challenge_page(html):
            return html
    except Exception:
        pass
    return None


def _fetch(client: httpx.Client, url: str) -> Optional[str]:
    was_blocked = False
    try:
        resp = client.get(url)
        if resp.status_code == 200 and resp.text and not _looks_like_challenge_page(resp.text):
            return resp.text
        # A plain 404/redirect-loop/etc. just means this specific path doesn't
        # exist on the site — that's normal and fast, NOT a sign of blocking.
        # Only treat it as blocked (worth the slow fallback chain below) for
        # actual bot-defense signals: 403 Forbidden, or a 200 that's really a
        # bot-challenge page.
        if resp.status_code == 403 or (resp.status_code == 200 and _looks_like_challenge_page(resp.text)):
            was_blocked = True
    except Exception:
        # Network/timeout errors are ambiguous (could be blocking, could be
        # transient) — worth trying the fallback chain.
        was_blocked = True

    if not was_blocked:
        return None

    # Actually blocked — try fallbacks in order, cheapest/fastest first,
    # stopping as soon as one actually reaches the real page: the stealth
    # browser (obscura), the same with a longer settle time, then crawl4ai's
    # real browser engine as a last resort.
    html = _fetch_via_obscura(url)
    if html:
        return html
    html = _fetch_via_obscura(url, wait_seconds=8)
    if html:
        return html
    return _fetch_via_crawl4ai(url)


def _classify_email(email: str, found: Dict[str, Any]) -> None:
    email = email.strip().strip(".,;")
    if not EMAIL_RE.fullmatch(email):
        return
    lower = email.lower()
    if any(k in lower for k in WHOLESALE_KEYWORDS) and not found["wholesale_email"]:
        found["wholesale_email"] = email
    elif any(k in lower for k in PRESS_KEYWORDS) and not found["press_email"]:
        found["press_email"] = email
    elif not found["general_email"]:
        found["general_email"] = email


def extract_verified_contact(base_url: str) -> Dict[str, Any]:
    """
    Crawls a handful of likely pages on the real site and extracts only
    contact details that are literally present. Never guesses a pattern like
    info@domain — only what actually appears as a mailto:/tel: link or in
    visible page text.
    """
    found: Dict[str, Any] = {
        "wholesale_email": None,
        "general_email": None,
        "press_email": None,
        "phone": None,
        "instagram": None,
        "tiktok": None,
        "facebook": None,
        "pinterest": None,
        "linkedin": None,
        "checked_urls": [],
        "category_signals": set(),
        "has_womenswear_signal": False,
        "has_menswear_signal": False,
        "has_multibrand_signal": False,
    }

    parsed_base = urlparse(base_url)
    root = f"{parsed_base.scheme}://{parsed_base.netloc}"

    with httpx.Client(headers=HEADERS, timeout=8.0, follow_redirects=True) as client:
        for path in CANDIDATE_PATHS:
            url = urljoin(root, path)
            html = _fetch(client, url)
            if not html:
                continue
            found["checked_urls"].append(url)
            soup = BeautifulSoup(html, "html.parser")

            for a in soup.select("a[href^='mailto:']"):
                email = a["href"].replace("mailto:", "").split("?")[0].strip()
                _classify_email(email, found)

            for m in EMAIL_RE.findall(soup.get_text(" ")):
                _classify_email(m, found)

            for a in soup.select("a[href^='tel:']"):
                if not found["phone"]:
                    found["phone"] = a["href"].replace("tel:", "").strip()

            for a in soup.find_all("a", href=True):
                href = a["href"].lower()
                for social in SOCIAL_DOMAINS:
                    key = social.split(".")[0]
                    if key in href and not found.get(key):
                        found[key] = a["href"]

            text_lower = soup.get_text(" ").lower()
            for kw in RTW_KEYWORDS:
                if kw in text_lower:
                    found["category_signals"].add(kw)
            if any(w in text_lower for w in WOMENSWEAR_SIGNAL_WORDS):
                found["has_womenswear_signal"] = True
            if any(w in text_lower for w in MENSWEAR_SIGNAL_WORDS):
                found["has_menswear_signal"] = True
            if any(w in text_lower for w in MULTIBRAND_SIGNAL_WORDS):
                found["has_multibrand_signal"] = True

            if found["wholesale_email"] and found["phone"]:
                break

    found["category_signals"] = sorted(found["category_signals"])
    return found


def search_yelp(term: str, location: str, max_results: int = 10, price_tier: str = "") -> List[Dict[str, Any]]:
    """
    Calls the real Yelp Fusion Business Search API. Returns [] (never
    fabricated results) if no API key is configured or the request fails.
    Yelp does not return a business's own website — only its Yelp listing,
    name, address, and phone — so the caller still has to resolve/verify the
    real site separately. price_tier (e.g. "150-300") maps to Yelp's own
    coarse 1-4 price-level filter — an approximate hint, not a verified price.
    """
    api_key = get_yelp_api_key()
    if not api_key:
        return []
    try:
        params = {
            "term": term,
            "location": location,
            "categories": "womenscloth",
            "limit": max(1, min(max_results, 20)),
        }
        yelp_price = PRICE_TIER_YELP.get(price_tier)
        if yelp_price:
            params["price"] = yelp_price
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                "https://api.yelp.com/v3/businesses/search",
                headers={"Authorization": f"Bearer {api_key}"},
                params=params,
            )
            if resp.status_code != 200:
                return []
            return resp.json().get("businesses", [])
    except Exception:
        return []


def search_places(text_query: str, max_results: int = 10, price_tier: str = "") -> List[Dict[str, Any]]:
    """
    Calls the real Google Places API (Text Search) and returns whatever it
    actually returns — real business names, addresses, and websites from
    Google's own directory. Returns [] (never fabricated results) if no API
    key is configured or the request fails.

    NOTE: Places' own `priceLevels` filter is NOT applied here — testing
    showed most small boutiques have no price-level data in Google's
    database at all, so that filter silently returns zero results for this
    business category. price_tier is only used as a text hint in the query
    string (see discover_many), never as a hard API-level filter.
    """
    api_key = get_places_api_key()
    if not api_key:
        return []
    try:
        body: Dict[str, Any] = {"textQuery": text_query, "maxResultCount": max(1, min(max_results, 20))}
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                "https://places.googleapis.com/v1/places:searchText",
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": api_key,
                    "X-Goog-FieldMask": (
                        "places.displayName,places.formattedAddress,"
                        "places.websiteUri,places.id,places.internationalPhoneNumber"
                    ),
                },
                json=body,
            )
            if resp.status_code != 200:
                return []
            return resp.json().get("places", [])
    except Exception:
        return []


def _candidates_from_yelp(businesses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for b in businesses:
        name = (b.get("name") or "").strip()
        if not name:
            continue
        loc = b.get("location") or {}
        address = ", ".join(loc.get("display_address") or []) or ""
        out.append({
            "name": name,
            "address": address,
            "phone": b.get("display_phone") or b.get("phone") or "",
            "website": "",  # Yelp search never returns the business's own site
        })
    return out


def _candidates_from_places(places: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for p in places:
        name = ((p.get("displayName") or {}).get("text") or "").strip()
        if not name:
            continue
        out.append({
            "name": name,
            "address": p.get("formattedAddress", "") or "",
            "phone": p.get("internationalPhoneNumber", "") or "",
            "website": p.get("websiteUri", "") or "",
        })
    return out


def discover_many(query: str, neighborhood: str, limit: int, city: str = "", state: str = "",
                   price_tier: str = "") -> Dict[str, Any]:
    """
    Broad discovery: asks a real business directory (Yelp first if
    configured, else Google Places) for real businesses matching the
    query/location, then live-verifies each candidate's own website the same
    way single-store lookup does. Contact fields stay blank (never guessed)
    for any candidate whose site doesn't publish them, or whose website
    couldn't be found/resolved at all.

    Filters out (from this response and from being saved) candidates whose
    real site clearly signals menswear-only. Candidates that don't show clear
    evidence of carrying multiple brands (vs. being a single designer's own
    store) are kept but flagged honestly rather than silently assumed to fit.

    price_tier is passed straight to Yelp/Places' own coarse price-level
    filter — a real hint from those platforms, not a verified per-item price
    (this app doesn't crawl product pages for exact prices).
    """
    yelp_key = get_yelp_api_key()
    places_key = get_places_api_key()
    if not yelp_key and not places_key:
        return {
            "results": [],
            "message": (
                "Broad discovery needs a Yelp or Google Places API key to look up real businesses for "
                "this search (set YELP_API_KEY and/or GOOGLE_PLACES_API_KEY in a .env file — see "
                ".env.example). In the meantime, try a specific store name or website instead."
            ),
        }

    if city.strip():
        location_label = f"{city.strip()}, {state.strip()}" if state.strip() else city.strip()
    elif neighborhood and neighborhood.lower() != "all":
        location_label = f"{neighborhood}, New York, NY"
    else:
        location_label = "New York, NY"

    base_term = query.strip() if (query and not is_broad_query(query)) else "women's multi-brand boutique (not a single designer's own store)"
    price_label = PRICE_TIER_LABELS.get(price_tier, "")

    candidates: List[Dict[str, Any]] = []
    source_label = ""
    if yelp_key:
        businesses = search_yelp(base_term, location_label, max_results=limit or 10, price_tier=price_tier)
        candidates = _candidates_from_yelp(businesses)
        source_label = "Yelp"
    if not candidates and places_key:
        # NOTE: do not append a price phrase to the Places text query — testing
        # showed it breaks the match entirely (returns 0 results), likely
        # because Places' text search treats it as a literal, unmatchable
        # phrase rather than a soft hint. Google Places has no reliable
        # per-item price data for small boutiques anyway, so price filtering
        # only actually works through Yelp's structured price field above.
        text_query = f"{base_term} in {location_label}"
        places = search_places(text_query, max_results=limit or 10)
        candidates = _candidates_from_places(places)
        source_label = "Google Places"

    if not candidates:
        return {"results": [], "message": f"No businesses found for '{base_term}' in {location_label}."}

    price_note = ""
    if price_label:
        if source_label == "Yelp":
            price_note = (
                f" Price tier requested: {price_label} — filtered using Yelp's own coarse price "
                f"rating for the business, not an independently verified per-item price."
            )
        else:
            price_note = (
                f" Price tier requested ({price_label}) could NOT actually be applied — Google Places "
                f"has no reliable per-item price data for most small boutiques, so this result set is "
                f"unfiltered by price. Verify pricing manually."
            )

    results: List[Dict[str, Any]] = []
    skipped_no_contact = 0
    skipped_menswear = 0
    for c in candidates:
        name = c["name"]

        already = get_retailer_by_exact_name(name)
        if already:
            results.append(already)
            continue

        website = c["website"] or (resolve_official_domain(name) or "")

        # Check the business's own name/URL for gender and multi-brand
        # signals too — not just fetched page text. A listing's own name can
        # say "Multi-brand Retail Shop" outright, and a URL can say
        # "mens-store" even when the generic homepage text doesn't use any of
        # the exact phrases we scan for.
        name_and_url_lower = f"{name} {website}".lower()
        facts: Dict[str, Any] = {
            "wholesale_email": None, "general_email": None, "press_email": None,
            "phone": c["phone"] or None, "instagram": None, "tiktok": None,
            "facebook": None, "pinterest": None, "linkedin": None,
            "checked_urls": [], "category_signals": [],
            "has_womenswear_signal": any(w in name_and_url_lower for w in WOMENSWEAR_SIGNAL_WORDS),
            "has_menswear_signal": any(w in name_and_url_lower for w in MENSWEAR_SIGNAL_WORDS)
                or "-mens-" in name_and_url_lower or "/mens" in name_and_url_lower or "mens-store" in name_and_url_lower,
            "has_multibrand_signal": any(w in name_and_url_lower for w in MULTIBRAND_SIGNAL_WORDS)
                or "multi-brand" in name_and_url_lower or "multibrand" in name_and_url_lower,
        }
        site_note = f"No official website could be found for this business via {source_label} — contact info not verified."
        if website:
            fetched = extract_verified_contact(website)
            for k in ("wholesale_email", "general_email", "press_email",
                      "instagram", "tiktok", "facebook", "pinterest", "linkedin"):
                facts[k] = fetched.get(k) or facts.get(k)
            facts["phone"] = fetched.get("phone") or facts["phone"]
            facts["checked_urls"] = fetched.get("checked_urls", [])
            facts["category_signals"] = fetched.get("category_signals", [])
            # OR with the name/URL-derived signals above — either source
            # confirming a signal is enough; neither should suppress the other.
            facts["has_womenswear_signal"] = facts["has_womenswear_signal"] or fetched.get("has_womenswear_signal", False)
            facts["has_menswear_signal"] = facts["has_menswear_signal"] or fetched.get("has_menswear_signal", False)
            facts["has_multibrand_signal"] = facts["has_multibrand_signal"] or fetched.get("has_multibrand_signal", False)
            site_note = None

        # Menswear-only exclusion: the business's own name/URL or its real
        # site signals men's clothing with no women's signal at all — not
        # useful for the showroom' women's wholesale business, so skip it entirely
        # rather than show a mismatched result.
        if facts["has_menswear_signal"] and not facts["has_womenswear_signal"]:
            skipped_menswear += 1
            continue

        summary = build_verified_summary(
            store_name=name, checked_urls=facts["checked_urls"],
            wholesale_email=facts["wholesale_email"], general_email=facts["general_email"],
            category_signals=facts["category_signals"],
        )
        source_note = f"Business name and address confirmed via {source_label}.{price_note}"
        brand_note = (
            None if facts["has_multibrand_signal"] else
            " Could not confirm this store carries multiple brands (vs. being a single designer's own "
            "flagship store) — verify manually before treating it as a multi-brand wholesale prospect."
        )
        why_it_fits = " ".join(filter(None, [site_note, summary["why_it_fits"], source_note, brand_note]))

        candidate: Dict[str, Any] = {
            "store_name": name,
            "website": website,
            "instagram": facts["instagram"] or "",
            "tiktok": facts["tiktok"] or "",
            "facebook": facts["facebook"] or "",
            "pinterest": facts["pinterest"] or "",
            "linkedin": facts["linkedin"] or "",
            "phone": facts["phone"] or "",
            "address": c["address"],
            "neighborhood": location_label,
            "owner_name": "", "owner_title": "", "owner_email": "", "buyer_owner": "",
            "contact_email": facts["wholesale_email"] or facts["general_email"] or "",
            "wholesale_email": facts["wholesale_email"] or "",
            "support_email": facts["general_email"] or "",
            "press_email": facts["press_email"] or "",
            "brands_carried": "",
            "estimated_price_range": price_label,
            "price_min": None, "price_max": None,
            "womens_categories": ", ".join(facts["category_signals"]) if facts["category_signals"] else "",
            "store_positioning": "", "aesthetic": "",
            "why_it_fits": why_it_fits,
            "potential_brand_compatibility": summary["potential_brand_compatibility"],
            "source_evidence": (
                f"{source_label} lookup for '{base_term}' in {location_label}; "
                + ("live-verified " + "; ".join(facts["checked_urls"][:2]) if facts["checked_urls"] else "no website found to verify")
            ),
            "date_verified": datetime.now().strftime("%Y-%m-%d"),
        }

        has_contact = any([facts["wholesale_email"], facts["general_email"], facts["phone"]])
        if not has_contact:
            # No verified contact channel at all — don't permanently save this
            # into the cache (it would just pollute future searches with an
            # unactionable record); skip it from this response too rather than
            # show a 0-score placeholder.
            skipped_no_contact += 1
            continue

        evaluation = evaluate_verified_fit(candidate, facts)
        candidate.update(evaluation)

        new_id = save_new_retailer(candidate)
        candidate["id"] = new_id
        results.append(candidate)

    if not results:
        reasons = []
        if skipped_no_contact:
            reasons.append(f"{skipped_no_contact} had no verifiable email/phone")
        if skipped_menswear:
            reasons.append(f"{skipped_menswear} looked like menswear-only stores")
        reason_text = " and ".join(reasons) if reasons else "none matched"
        return {
            "results": [],
            "message": (
                f"Found businesses via {source_label} for '{base_term}' in {location_label}, but {reason_text} "
                f"— no records were created to avoid guessing or showing a mismatched result."
            ),
        }

    return {"results": results[:limit] if limit else results, "message": None}


def live_discover_retailers(query: str, neighborhood: str = "", limit: int = 10, city: str = "",
                             state: str = "", price_tier: str = "") -> Dict[str, Any]:
    """
    Live discovery: resolves a real official website for the query, fetches a
    handful of its real pages, and extracts only contact details that are
    literally published there. Never invents an email, phone, or address.

    A broad query (empty, or a phrase like "best boutiques in SoHo") is
    routed to bulk discovery (Yelp, falling back to Google Places) instead of
    trying to resolve one official site for the whole phrase. city/state (if
    given) take priority over the NYC-only neighborhood dropdown, so this
    works for any city, not just New York.

    Returns {"results": [...], "message": Optional[str]} — message explains
    why no record was created when verification was not possible, instead of
    silently returning nothing.
    """
    broad = is_broad_query(query)

    if broad:
        existing = search_retailers(query="", neighborhood=neighborhood or city, limit=limit)
        if existing:
            return {"results": existing, "message": None}
        return discover_many(query, neighborhood, limit, city=city, state=state, price_tier=price_tier)

    # Specific store lookup: check for an EXACT name match only. A fuzzy
    # multi-field match here could return a completely different, unrelated
    # cached store just because the query happened to appear as a substring
    # of its brand list or category text — misleading for a "look up this
    # one business" action, even though that same fuzzy matching is exactly
    # what you want when browsing the Verified Cache.
    exact = get_retailer_by_exact_name(query)
    if exact:
        return {"results": [exact], "message": None}

    domain = resolve_official_domain(query)
    if not domain:
        return {
            "results": [],
            "message": (
                f"Could not confidently locate an official website for '{query}'. "
                f"No record was created — try a more specific store name or paste the website URL directly."
            ),
        }

    facts = extract_verified_contact(domain)

    has_any_contact = any([facts["wholesale_email"], facts["general_email"], facts["phone"]])
    if not has_any_contact:
        return {
            "results": [],
            "message": (
                f"Found a likely site ({domain}) but no publicly listed email or phone was found on it. "
                f"No record was created to avoid guessing contact info."
            ),
        }

    clean_name = query.strip().title()
    nh = neighborhood if neighborhood and neighborhood.lower() != "all" else "New York City"

    summary = build_verified_summary(
        store_name=clean_name,
        checked_urls=facts["checked_urls"],
        wholesale_email=facts["wholesale_email"],
        general_email=facts["general_email"],
        category_signals=facts["category_signals"],
    )

    candidate: Dict[str, Any] = {
        "store_name": clean_name,
        "website": domain,
        "instagram": facts["instagram"] or "",
        "tiktok": facts["tiktok"] or "",
        "facebook": facts["facebook"] or "",
        "pinterest": facts["pinterest"] or "",
        "linkedin": facts["linkedin"] or "",
        "phone": facts["phone"] or "",
        "address": "",
        "neighborhood": nh,
        "owner_name": "",
        "owner_title": "",
        "owner_email": "",
        "buyer_owner": "",
        "contact_email": facts["wholesale_email"] or facts["general_email"] or "",
        "wholesale_email": facts["wholesale_email"] or "",
        "support_email": facts["general_email"] or "",
        "press_email": facts["press_email"] or "",
        "brands_carried": "",
        "estimated_price_range": "",
        "price_min": None,
        "price_max": None,
        "womens_categories": ", ".join(facts["category_signals"]) if facts["category_signals"] else "",
        "store_positioning": "",
        "aesthetic": "",
        "why_it_fits": summary["why_it_fits"],
        "potential_brand_compatibility": summary["potential_brand_compatibility"],
        "source_evidence": "Live-verified: " + "; ".join(facts["checked_urls"][:3]),
        "date_verified": datetime.now().strftime("%Y-%m-%d"),
    }

    evaluation = evaluate_verified_fit(candidate, facts)
    candidate.update(evaluation)

    new_id = save_new_retailer(candidate)
    candidate["id"] = new_id
    return {"results": [candidate], "message": None}
