#!/usr/bin/env python3
"""
Оркестратор: запускает оба скрапера последовательно
"""

import subprocess
import sys
import time
from datetime import datetime

def run_scraper(script: str, name: str):
    """Запуск скрапера с мониторингом"""
    print(f"\n{'='*60}")
    print(f"Starting {name}")
    print(f"{'='*60}")
    
    start = time.time()
    
    try:
        result = subprocess.run(
            [sys.executable, script],
            capture_output=False,
            text=True,
            check=True
        )
        duration = time.time() - start
        print(f"\n✓ {name} completed in {duration:.1f}s")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n✗ {name} failed with code {e.returncode}")
        return False

def main():
    print(f"App Discovery Pipeline - {datetime.now()}")
    
   
    
    # 2. App Store
    as_ok = run_scraper("as_scraper.py", "App Store Scraper")
    
    # Итог
    print(f"\n{'='*60}")
    print("PIPELINE COMPLETE")
    print(f"{'='*60}")
    print(f"Google Play: {'✓' if gp_ok else '✗'}")
    print(f"App Store: {'✓' if as_ok else '✗'}")
    
    # Чтение результатов
    try:
        import pandas as pd
        df = pd.read_csv("app_discovery_master.csv")
        print(f"\nTotal apps in master file: {len(df)}")
        print(f"\nBy store:")
        print(df['source'].value_counts())
        print(f"\nBy region (top 5):")
        print(df['region'].value_counts().head())
        print(f"\nTop revenue:")
        print(df.nlargest(5, 'est_revenue_30d')[['name', 'source', 'rating', 'est_revenue_30d']])
    except Exception as e:
        print(f"Could not read results: {e}")

if __name__ == "__main__":
    main()
