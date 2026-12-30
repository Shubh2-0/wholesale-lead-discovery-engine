"""
Main FastAPI server for Wholesale Lead Discovery Engine.
Provides REST API endpoints for search, suggestions, history, deep inspection, and CSV/PDF export.
"""

from fastapi import FastAPI, Query, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
import os
import io
from typing import Optional, List

from .database import (
    init_db, search_retailers, get_retailer_by_id, record_search_history,
    get_search_history, save_new_retailer
)
from .export_service import generate_csv, generate_pdf
from .discovery_engine import is_broad_query, live_discover_retailers

app = FastAPI(
    title="Wholesale Lead Discovery Engine API",
    description="Wholesale Retailer Qualification & Discovery Engine for Contemporary Fashion Brands",
    version="1.0.0"
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    init_db()

@app.get("/api/search")
def search(
    q: Optional[str] = Query("", description="Search term (brand, store name, category, aesthetic)"),
    neighborhood: Optional[str] = Query("", description="Filter by NYC neighborhood (legacy; use city/state for other cities)"),
    city: Optional[str] = Query("", description="City to search in Live Verify mode, e.g. 'Manhattan'"),
    state: Optional[str] = Query("", description="State/region to search in Live Verify mode, e.g. 'NY'"),
    price_tier: Optional[str] = Query("", description="Approximate price hint: under-150, 150-300, 300-500, or 500-plus"),
    use_cache: bool = Query(True, description="True to use SQLite/Text cache, False for live discovery pass"),
    limit: int = Query(20, description="Max number of results to return (0 for all)"),
    min_score: int = Query(0, description="Minimum fit score threshold")
):
    """
    Search and filter retailers with caching support and configurable limits.
    """
    # Normalize general search phrases like "best boutique in new york" or "best women's boutiques"
    clean_q = (q or "").strip()
    clean_nh = neighborhood or ""
    clean_city = (city or "").strip()
    clean_state = (state or "").strip()
    clean_price_tier = (price_tier or "").strip()

    search_term = "" if is_broad_query(clean_q) else clean_q
    message = None

    if use_cache:
        results = search_retailers(query=search_term, neighborhood=clean_nh or clean_city, min_score=min_score, limit=limit)
    else:
        # live_discover_retailers does its own broad-vs-specific detection on
        # the raw query, so pass clean_q (not the cache-only search_term).
        discovery = live_discover_retailers(
            query=clean_q, neighborhood=clean_nh, limit=limit,
            city=clean_city, state=clean_state, price_tier=clean_price_tier,
        )
        results = discovery["results"]
        message = discovery["message"]

    # Record search in history
    record_search_history(
        query=q or "Best Women's Boutiques in NYC",
        neighborhood=clean_city or neighborhood or "All NYC",
        use_cache=use_cache,
        result_count=len(results)
    )

    return {
        "query": q,
        "neighborhood": neighborhood,
        "city": city,
        "state": state,
        "price_tier": price_tier,
        "use_cache": use_cache,
        "total_results": len(results),
        "results": results,
        "message": message
    }

@app.get("/api/suggestions")
def get_suggestions(q: Optional[str] = Query("", description="Partial query for autocomplete")):
    """
    Returns smart curated suggestions tailored for 'Best Women's Boutiques in New York'
    and specific neighborhood/price/category segments.
    """
    all_suggestions = [
        # Flagship Curated Search Topics for the showroom
        {"title": "Best Women's Boutiques in New York ($100–$350)", "category": "Curated Search", "query": "Best Women's Boutiques in New York"},
        {"title": "Best Multi-Brand Boutiques in SoHo & Nolita", "category": "Curated Search", "query": "SoHo"},
        {"title": "Best Independent Boutiques in Lower East Side", "category": "Curated Search", "query": "Lower East Side"},
        {"title": "Best Contemporary Women's Boutiques (West Village)", "category": "Curated Search", "query": "West Village"},
        {"title": "Best Brooklyn Independent Boutiques (Williamsburg)", "category": "Curated Search", "query": "Williamsburg"},
        {"title": "Best Ready-to-Wear Contemporary Boutiques ($100–$400)", "category": "Category Search", "query": "ready-to-wear"},
        
        # Neighborhoods
        {"title": "SoHo / Nolita Boutiques", "category": "Neighborhood", "query": "SoHo"},
        {"title": "Lower East Side Boutiques", "category": "Neighborhood", "query": "Lower East Side"},
        {"title": "West Village Boutiques", "category": "Neighborhood", "query": "West Village"},
        {"title": "Williamsburg Boutiques", "category": "Neighborhood", "query": "Williamsburg"},
        {"title": "Greenpoint Boutiques", "category": "Neighborhood", "query": "Greenpoint"},
        {"title": "TriBeCa Boutiques", "category": "Neighborhood", "query": "TriBeCa"},
        {"title": "Hudson Yards Boutiques", "category": "Neighborhood", "query": "Hudson Yards"},
        
        # Top Verified Boutiques
        {"title": "The Frankie Shop (Lower East Side)", "category": "Top Boutique", "query": "The Frankie Shop"},
        {"title": "Clic (SoHo & West Village)", "category": "Top Boutique", "query": "Clic"},
        {"title": "No.6 Store (Nolita)", "category": "Top Boutique", "query": "No.6 Store"},
        {"title": "Maryam Nassir Zadeh (LES)", "category": "Top Boutique", "query": "Maryam Nassir Zadeh"},
        {"title": "Assembly New York (LES)", "category": "Top Boutique", "query": "Assembly New York"},
        {"title": "Sincerely, Tommy (Brooklyn)", "category": "Top Boutique", "query": "Sincerely, Tommy"},
        {"title": "Oroboro Store (Williamsburg)", "category": "Top Boutique", "query": "Oroboro Store"},
        {"title": "Warm (West Village)", "category": "Top Boutique", "query": "Warm"},
        {"title": "La Garçonne (TriBeCa)", "category": "Top Boutique", "query": "La Garçonne"},
        {"title": "The Conservatory (Hudson Yards)", "category": "Top Boutique", "query": "The Conservatory"}
    ]
    
    if not q:
        return {"suggestions": all_suggestions[:8]}
        
    q_clean = q.lower()
    filtered = [
        s for s in all_suggestions
        if q_clean in s["title"].lower() or q_clean in s["query"].lower() or q_clean in s["category"].lower()
    ]
    
    # If user types "best" or "boutique" or "women", ensure top curated searches are shown first
    if any(k in q_clean for k in ["best", "boutique", "women", "new york", "nyc"]):
        curated = [s for s in all_suggestions if s["category"] == "Curated Search"]
        for c in curated:
            if c not in filtered:
                filtered.insert(0, c)
                
    return {"suggestions": filtered[:8]}

@app.get("/api/history")
def history(limit: int = Query(10, description="Max history entries")):
    """
    Returns user search history for 1-click re-querying.
    """
    entries = get_search_history(limit=limit)
    return {"history": entries}

@app.get("/api/retailers/{retailer_id}")
def get_retailer(retailer_id: int):
    """
    Retrieves full 17-point dossier for a specific retailer.
    """
    retailer = get_retailer_by_id(retailer_id)
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer not found")
    return retailer

@app.get("/api/export/csv")
def export_csv(
    q: Optional[str] = Query(""),
    neighborhood: Optional[str] = Query(""),
    use_cache: bool = Query(True),
    min_score: int = Query(0)
):
    """
    Exports qualified wholesale leads to CSV.
    """
    results = search_retailers(query=q, neighborhood=neighborhood, min_score=min_score, limit=500)
    csv_content = generate_csv(results)
    
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=Wholesale_Retailers.csv"}
    )

@app.get("/api/export/pdf")
def export_pdf(
    q: Optional[str] = Query(""),
    neighborhood: Optional[str] = Query(""),
    use_cache: bool = Query(True),
    min_score: int = Query(0)
):
    """
    Generates executive styled PDF Showroom Dossier.
    """
    results = search_retailers(query=q, neighborhood=neighborhood, min_score=min_score, limit=500)
    pdf_bytes = generate_pdf(results)
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=Showroom_Target_Accounts.pdf"}
    )

# Static Frontend mounting
frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

@app.get("/")
def serve_index():
    index_file = os.path.join(frontend_path, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Wholesale Lead Discovery Engine API is running. Frontend static directory ready."}
