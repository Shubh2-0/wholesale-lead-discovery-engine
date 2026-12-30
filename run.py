"""
Launcher for Wholesale Lead Discovery Engine Wholesale Retailer Discovery System.
Runs the FastAPI server serving both the REST API and the modern frontend.
"""

import uvicorn
import os
import sys

if __name__ == "__main__":
    print("=" * 70)
    print(" WHOLESALE LEAD DISCOVERY ENGINE - B2B WHOLESALE RETAILER INTELLIGENCE ENGINE")
    print(" SOHO, NEW YORK CITY")
    print("=" * 70)
    print("  [+] Initializing Verified NYC Retailer SQLite Database...")
    print("  [+] Local Tools Available: optional bin/obscura headless browser")
    print("  [+] Starting Web Application Server on http://localhost:8000")
    print("=" * 70)
    
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)

