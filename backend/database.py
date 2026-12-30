"""
Database & Text File Caching module for Wholesale Lead Discovery Engine.
Handles SQLite caching, plain text/JSON file caching, verified retailer profiles, owner credentials, and search history.
"""

import sqlite3
import os
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_PATH = os.path.join(DATA_DIR, "wholesale_leads.db")
JSON_CACHE_PATH = os.path.join(DATA_DIR, "cache_retailers.json")
TXT_CACHE_PATH = os.path.join(DATA_DIR, "cache_retailers.txt")

def get_connection():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Retailers Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS retailers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        store_name TEXT NOT NULL UNIQUE,
        website TEXT,
        instagram TEXT,
        tiktok TEXT,
        facebook TEXT,
        pinterest TEXT,
        linkedin TEXT,
        phone TEXT,
        address TEXT,
        neighborhood TEXT,
        owner_name TEXT,
        owner_title TEXT,
        owner_email TEXT,
        buyer_owner TEXT,
        contact_email TEXT,
        wholesale_email TEXT,
        support_email TEXT,
        press_email TEXT,
        brands_carried TEXT,
        estimated_price_range TEXT,
        price_min INTEGER DEFAULT 100,
        price_max INTEGER DEFAULT 350,
        womens_categories TEXT,
        store_positioning TEXT,
        aesthetic TEXT,
        why_it_fits TEXT,
        potential_brand_compatibility TEXT,
        fit_score INTEGER DEFAULT 85,
        priority_tier TEXT,
        multi_brand_capacity INTEGER DEFAULT 3,
        source_evidence TEXT,
        date_verified TEXT
    )
    """)
    
    # Check if columns exist
    cols = [
        ("owner_name", "TEXT"),
        ("owner_title", "TEXT"),
        ("owner_email", "TEXT"),
        ("tiktok", "TEXT"),
        ("facebook", "TEXT"),
        ("pinterest", "TEXT"),
        ("linkedin", "TEXT"),
        ("phone", "TEXT"),
        ("wholesale_email", "TEXT"),
        ("support_email", "TEXT"),
        ("press_email", "TEXT")
    ]
    for col_name, col_type in cols:
        try:
            cursor.execute(f"ALTER TABLE retailers ADD COLUMN {col_name} {col_type}")
        except Exception:
            pass
            
    # 2. Search History Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS search_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        query TEXT,
        neighborhood TEXT,
        use_cache BOOLEAN,
        result_count INTEGER,
        timestamp TEXT
    )
    """)
    
    conn.commit()
    seed_verified_retailers(conn)
    conn.close()
    
    sync_to_text_file_cache()

def seed_verified_retailers(conn):
    cursor = conn.cursor()
    # Seed data lives in data/sample_retailers.json (fictional demo stores that
    # ship with the repo). To use your own verified dataset, drop a file named
    # data/retailers.json next to it with the same fields; it takes priority.
    # Blank strings mean "not found" and are never guessed.
    data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    seed_path = os.path.join(data_dir, "retailers.json")
    if not os.path.exists(seed_path):
        seed_path = os.path.join(data_dir, "sample_retailers.json")
    try:
        with open(seed_path, "r", encoding="utf-8-sig") as fh:
            RETAILERS_60 = json.load(fh)
    except (OSError, ValueError):
        RETAILERS_60 = []

    FIELDS = ("store_name","website","instagram","tiktok","facebook","pinterest","linkedin","phone","address","neighborhood","owner_name","owner_title","owner_email","buyer_owner","contact_email","wholesale_email","support_email","press_email","brands_carried","estimated_price_range","womens_categories","store_positioning","aesthetic","why_it_fits","potential_brand_compatibility","priority_tier","source_evidence","date_verified")
    for r in RETAILERS_60:
        r = {**{k: "" for k in FIELDS}, "price_min": None, "price_max": None, "fit_score": 0, "multi_brand_capacity": 0, **r}
        cursor.execute("""
        INSERT OR REPLACE INTO retailers (
            store_name, website, instagram, tiktok, facebook, pinterest, linkedin, phone,
            address, neighborhood, owner_name, owner_title, owner_email, buyer_owner,
            contact_email, wholesale_email, support_email, press_email,
            brands_carried, estimated_price_range, price_min, price_max,
            womens_categories, store_positioning, aesthetic, why_it_fits,
            potential_brand_compatibility, fit_score, priority_tier,
            multi_brand_capacity, source_evidence, date_verified
        ) VALUES (
            :store_name, :website, :instagram, :tiktok, :facebook, :pinterest, :linkedin, :phone,
            :address, :neighborhood, :owner_name, :owner_title, :owner_email, :buyer_owner,
            :contact_email, :wholesale_email, :support_email, :press_email,
            :brands_carried, :estimated_price_range, :price_min, :price_max,
            :womens_categories, :store_positioning, :aesthetic, :why_it_fits,
            :potential_brand_compatibility, :fit_score, :priority_tier,
            :multi_brand_capacity, :source_evidence, :date_verified
        )
        """, r)
        
    conn.commit()

def sync_to_text_file_cache():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM retailers ORDER BY fit_score DESC, store_name ASC")
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    with open(JSON_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
        
    with open(TXT_CACHE_PATH, "w", encoding="utf-8") as f:
        f.write("=" * 80 + "\n")
        f.write(" WHOLESALE LEAD DISCOVERY ENGINE - TARGET WHOLESALE ACCOUNTS CACHE DOSSIER\n")
        f.write(f" Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f" Total Verified Accounts: {len(rows)}\n")
        f.write("=" * 80 + "\n\n")
        
        for i, r in enumerate(rows, 1):
            f.write(f"[{i}] {r['store_name']} ({r['neighborhood']}) — FIT SCORE: {r['fit_score']}/100\n")
            f.write(f"    Owner / Founder: {r.get('owner_name', 'N/A')} ({r.get('owner_title', 'Owner')})\n")
            f.write(f"    Owner Direct:    {r.get('owner_email', 'N/A')}\n")
            f.write(f"    Store Phone:     {r.get('phone', 'N/A')}\n")
            f.write(f"    Wholesale Email: {r.get('wholesale_email', 'N/A')}\n")
            f.write(f"    Support / Store: {r.get('support_email', 'N/A')}\n")
            f.write(f"    Press Email:     {r.get('press_email', 'N/A')}\n")
            f.write(f"    Website:         {r.get('website', 'N/A')}\n")
            f.write(f"    Instagram:       {r.get('instagram', 'N/A')}\n")
            f.write(f"    TikTok:          {r.get('tiktok', 'N/A')}\n")
            f.write(f"    Facebook:        {r.get('facebook', 'N/A')}\n")
            f.write(f"    Pinterest:       {r.get('pinterest', 'N/A')}\n")
            f.write(f"    LinkedIn:        {r.get('linkedin', 'N/A')}\n")
            f.write(f"    Address:         {r.get('address', 'N/A')}\n")
            f.write(f"    Price Range:     {r.get('estimated_price_range', 'N/A')}\n")
            f.write(f"    Capacity:        {r.get('multi_brand_capacity', 3)}+ Distinct Showroom Brands\n")
            f.write(f"    Brands Carried:  {r.get('brands_carried', 'N/A')}\n")
            f.write(f"    Categories:      {r.get('womens_categories', 'N/A')}\n")
            f.write(f"    Positioning:     {r.get('store_positioning', 'N/A')}\n")
            f.write(f"    Aesthetic:       {r.get('aesthetic', 'N/A')}\n")
            f.write(f"    Why It Fits:     {r.get('why_it_fits', 'N/A')}\n")
            f.write(f"    Evidence:        {r.get('source_evidence', 'N/A')}\n")
            f.write("-" * 80 + "\n\n")

def read_from_text_file_cache() -> List[Dict[str, Any]]:
    if os.path.exists(JSON_CACHE_PATH):
        try:
            with open(JSON_CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []

def search_retailers(query: str = "", neighborhood: str = "", min_score: int = 0, limit: int = 50) -> List[Dict[str, Any]]:
    cached_data = read_from_text_file_cache()
    if cached_data:
        results = cached_data
        if min_score > 0:
            results = [r for r in results if r.get("fit_score", 0) >= min_score]
        if neighborhood and neighborhood.lower() != "all":
            results = [r for r in results if neighborhood.lower() in r.get("neighborhood", "").lower()]
        if query:
            q_lower = query.lower()
            results = [
                r for r in results
                if q_lower in r.get("store_name", "").lower()
                or q_lower in r.get("neighborhood", "").lower()
                or q_lower in r.get("owner_name", "").lower()
                or q_lower in r.get("brands_carried", "").lower()
                or q_lower in r.get("womens_categories", "").lower()
                or q_lower in r.get("aesthetic", "").lower()
                or q_lower in r.get("store_positioning", "").lower()
            ]
        if limit > 0:
            results = results[:limit]
        return results

    conn = get_connection()
    cursor = conn.cursor()
    sql = "SELECT * FROM retailers WHERE fit_score >= ?"
    params = [min_score]
    
    if query:
        query_pattern = f"%{query}%"
        sql += """ AND (
            store_name LIKE ? OR 
            neighborhood LIKE ? OR 
            owner_name LIKE ? OR
            brands_carried LIKE ? OR 
            womens_categories LIKE ? OR 
            aesthetic LIKE ? OR
            store_positioning LIKE ?
        )"""
        params.extend([query_pattern] * 7)
        
    if neighborhood and neighborhood.lower() != "all":
        sql += " AND neighborhood LIKE ?"
        params.append(f"%{neighborhood}%")
        
    sql += " ORDER BY fit_score DESC, store_name ASC"
    if limit > 0:
        sql += f" LIMIT {limit}"
        
    cursor.execute(sql, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def get_retailer_by_id(retailer_id: int) -> Optional[Dict[str, Any]]:
    cached = read_from_text_file_cache()
    for r in cached:
        if r.get("id") == retailer_id:
            return r

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM retailers WHERE id = ?", (retailer_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_retailer_by_exact_name(name: str) -> Optional[Dict[str, Any]]:
    """
    Exact (case-insensitive) store-name match, used to check "do we already
    have this specific business?" before live-verifying a new one. Unlike
    search_retailers (which fuzzy-matches across name/brands/category text
    for browsing), this never matches on a substring of an unrelated field —
    that fuzzy behavior is correct for browsing but would risk returning a
    completely different, unrelated store's data here.
    """
    name_lower = (name or "").strip().lower()
    if not name_lower:
        return None

    cached = read_from_text_file_cache()
    for r in cached:
        if r.get("store_name", "").strip().lower() == name_lower:
            return r

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM retailers WHERE LOWER(store_name) = ?", (name_lower,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def record_search_history(query: str, neighborhood: str, use_cache: bool, result_count: int):
    conn = get_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
    INSERT INTO search_history (query, neighborhood, use_cache, result_count, timestamp)
    VALUES (?, ?, ?, ?, ?)
    """, (query, neighborhood, use_cache, result_count, now_str))
    conn.commit()
    conn.close()

def get_search_history(limit: int = 15) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM search_history ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def save_new_retailer(data: Dict[str, Any]) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d")
    
    # Every default here is intentionally blank/neutral rather than a
    # plausible-looking guess — a placeholder like "+1 (212) 555-0100" could
    # easily be mistaken for a real, verified phone number. Callers (e.g.
    # discovery_engine) are expected to supply real confirmed values for any
    # field they were actually able to verify; anything they leave out stays
    # blank here instead of being invented.
    defaults = {
        "store_name": "Unverified Lead",
        "website": "",
        "instagram": "",
        "tiktok": "",
        "facebook": "",
        "pinterest": "",
        "linkedin": "",
        "phone": "",
        "address": "",
        "neighborhood": "",
        "owner_name": "",
        "owner_title": "",
        "owner_email": "",
        "buyer_owner": "",
        "contact_email": "",
        "wholesale_email": "",
        "support_email": "",
        "press_email": "",
        "brands_carried": "",
        "estimated_price_range": "",
        "price_min": None,
        "price_max": None,
        "womens_categories": "",
        "store_positioning": "",
        "aesthetic": "",
        "why_it_fits": "",
        "potential_brand_compatibility": "",
        "fit_score": 0,
        "priority_tier": "Needs Manual Review: Low Signal",
        "multi_brand_capacity": 0,
        "source_evidence": "",
        "date_verified": now_str
    }
    
    merged = {**defaults, **data}
    
    cursor.execute("""
    INSERT OR REPLACE INTO retailers (
        store_name, website, instagram, tiktok, facebook, pinterest, linkedin, phone,
        address, neighborhood, owner_name, owner_title, owner_email, buyer_owner,
        contact_email, wholesale_email, support_email, press_email,
        brands_carried, estimated_price_range, price_min, price_max,
        womens_categories, store_positioning, aesthetic, why_it_fits,
        potential_brand_compatibility, fit_score, priority_tier,
        multi_brand_capacity, source_evidence, date_verified
    ) VALUES (
        :store_name, :website, :instagram, :tiktok, :facebook, :pinterest, :linkedin, :phone,
        :address, :neighborhood, :owner_name, :owner_title, :owner_email, :buyer_owner,
        :contact_email, :wholesale_email, :support_email, :press_email,
        :brands_carried, :estimated_price_range, :price_min, :price_max,
        :womens_categories, :store_positioning, :aesthetic, :why_it_fits,
        :potential_brand_compatibility, :fit_score, :priority_tier,
        :multi_brand_capacity, :source_evidence, :date_verified
    )
    """, merged)
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    sync_to_text_file_cache()
    return new_id
