#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
App Store Scraper — исправленная версия
Исправления: итеративный поиск прокси (без рекурсии), защита от бесконечного цикла
"""

import json
import random
import time
import csv
import sqlite3
import os
import signal
import sys
from typing import Dict, List, Optional
from datetime import datetime
import requests

from config import (
    REGIONS, CATEGORIES, CATEGORY_QUERIES, AS_CATEGORY_IDS,
    REVENUE_MULTIPLIERS, MAX_RATING, MIN_REVENUE, MAX_REVENUE,
    DELAY_MIN, DELAY_MAX, APPS_PER_QUERY, MAX_QUERIES_PER_CATEGORY,
    AS_OUTPUT_PREFIX
)

PROXY_FILE = "proxy_db.jsonl"
PERIOD_DAYS = 30
STATE_DB = "as_state.db"
RESULTS_CSV = f"{AS_OUTPUT_PREFIX}_{PERIOD_DAYS}d_running.csv"
CHECKPOINT_EVERY = 5
PROXY_MAX_FAILURES = 3
ITUNES_SEARCH_URL = "https://itunes.apple.com/search"

SHUTDOWN_REQUESTED = False


def signal_handler(signum, frame):
    global SHUTDOWN_REQUESTED
    print(f"\n[AS] Завершение, сохраняем...")
    SHUTDOWN_REQUESTED = True


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


class StateManager:
    """SQLite с защитой от двойного закрытия"""
    
    def __init__(self, db_path: str = STATE_DB):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute('PRAGMA journal_mode=WAL;')
        self.conn.execute('PRAGMA synchronous=NORMAL;')
        self._init_db()
        self.checkpoint_counter = 0
        self._session_id = None
        self._closed = False
    
    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS completed_tasks (
                region TEXT, category TEXT, query TEXT,
                completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                apps_found INTEGER DEFAULT 0, apps_saved INTEGER DEFAULT 0,
                PRIMARY KEY (region, category, query)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS processed_apps (
                app_id TEXT PRIMARY KEY,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                region TEXT, category TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                finished_at TIMESTAMP, total_tasks INTEGER DEFAULT 0,
                total_apps INTEGER DEFAULT 0, status TEXT DEFAULT 'running'
            )
        ''')
        self.conn.commit()
    
    def start_session(self) -> int:
        cursor = self.conn.cursor()
        cursor.execute("INSERT INTO sessions (status) VALUES ('running')")
        self.conn.commit()
        self._session_id = cursor.lastrowid
        return self._session_id
    
    def finish_session(self, tasks: int, apps: int, status: str = 'completed'):
        if self._session_id and not self._closed:
            cursor = self.conn.cursor()
            cursor.execute('''
                UPDATE sessions SET finished_at = CURRENT_TIMESTAMP,
                total_tasks = ?, total_apps = ?, status = ? WHERE session_id = ?
            ''', (tasks, apps, status, self._session_id))
            self.conn.commit()
    
    def is_task_completed(self, region: str, category: str, query: str) -> bool:
        if self._closed:
            return False
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT 1 FROM completed_tasks 
            WHERE region = ? AND category = ? AND query = ?
        ''', (region, category, query))
        return cursor.fetchone() is not None
    
    def mark_task_completed(self, region: str, category: str, query: str,
                          apps_found: int, apps_saved: int, immediate: bool = False):
        if self._closed:
            return
        self.checkpoint_counter += 1
        if immediate or self.checkpoint_counter >= CHECKPOINT_EVERY:
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO completed_tasks 
                (region, category, query, apps_found, apps_saved)
                VALUES (?, ?, ?, ?, ?)
            ''', (region, category, query, apps_found, apps_saved))
            self.conn.commit()
            if not immediate:
                print(f"[AS] Checkpoint: {region}/{category}/{query}")
                self.checkpoint_counter = 0
    
    def is_app_processed(self, app_id: str) -> bool:
        if self._closed:
            return False
        cursor = self.conn.cursor()
        cursor.execute('SELECT 1 FROM processed_apps WHERE app_id = ?', (app_id,))
        return cursor.fetchone() is not None
    
    def mark_app_processed(self, app_id: str, region: str, category: str):
        if self._closed:
            return
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR IGNORE INTO processed_apps (app_id, region, category)
            VALUES (?, ?, ?)
        ''', (app_id, region, category))
    
    def get_progress(self) -> Dict:
        if self._closed:
            return {'completed_tasks': 0, 'total_tasks': 0, 'percent': 0, 'apps_processed': 0}
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM completed_tasks')
        completed = cursor.fetchone()[0]
        cursor.execute('SELECT COUNT(*) FROM processed_apps')
        apps_total = cursor.fetchone()[0]
        total_tasks = len(REGIONS) * len(CATEGORIES) * MAX_QUERIES_PER_CATEGORY
        return {
            'completed_tasks': completed,
            'total_tasks': total_tasks,
            'percent': (completed / total_tasks * 100) if total_tasks else 0,
            'apps_processed': apps_total
        }
    
    def commit(self):
        if not self._closed:
            self.conn.commit()
    
    def close(self):
        if not self._closed:
            self.conn.close()
            self._closed = True
    
    def reset(self):
        if self._closed:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._closed = False
        cursor = self.conn.cursor()
        cursor.execute('DELETE FROM completed_tasks')
        cursor.execute('DELETE FROM processed_apps')
        cursor.execute('DELETE FROM sessions')
        self.conn.commit()


class ResultsWriter:
    FIELDNAMES = [
        'Name', 'Store', 'Rating', 'Reviews', 'Estimated_Revenue',
        'Period_Days', 'Region', 'Category', 'App_ID', 'Bundle_ID',
        'Developer', 'Price', 'Currency', 'Content_Rating', 'Found_At'
    ]
    NUMERIC_FIELDS = {'Rating', 'Reviews', 'Estimated_Revenue', 'Period_Days', 'Price'}
    
    def __init__(self, filename: str = RESULTS_CSV):
        self.filename = filename
        self.file = None
        self.writer = None
        self.buffer = []
        self.buffer_size = 10
        self._init_file()
    
    def _init_file(self):
        file_exists = os.path.exists(self.filename) and os.path.getsize(self.filename) > 0
        self.file = open(self.filename, 'a', newline='', encoding='utf-8-sig')
        self.writer = csv.DictWriter(self.file, fieldnames=self.FIELDNAMES)
        if not file_exists:
            self.writer.writeheader()
            print(f"[AS] Создан файл: {self.filename}")
        else:
            print(f"[AS] Дозапись в: {self.filename}")
    
    def _validate_record(self, record: Dict) -> Dict:
        result = {}
        for field in self.FIELDNAMES:
            if field in record:
                result[field] = record[field]
            else:
                if field in self.NUMERIC_FIELDS:
                    result[field] = 0
                elif field == 'Found_At':
                    result[field] = datetime.now().isoformat()
                else:
                    result[field] = ''
        return result
    
    def add(self, record: Dict):
        validated = self._validate_record(record)
        self.buffer.append(validated)
        if len(self.buffer) >= self.buffer_size:
            self.flush()
    
    def flush(self):
        if not self.buffer:
            return
        for record in self.buffer:
            self.writer.writerow(record)
        self.file.flush()
        count = len(self.buffer)
        self.buffer = []
        print(f"[AS] Сохранено {count} записей")
    
    def close(self):
        self.flush()
        if self.file:
            self.file.close()


class ProxyManager:
    """
    Только HTTPS-прокси с ИТЕРАТИВНЫМ поиском (без рекурсии!)
    """
    
    def __init__(self, filepath: str = PROXY_FILE):
        self.proxies = []
        self.index = 0
        self.failure_count = {}
        self.banned_until = {}
        self._load(filepath)
        
        if not self.proxies:
            print("[ProxyManager AS] ⚠️ Нет HTTPS-прокси!")
        else:
            print(f"[ProxyManager AS] Загружено {len(self.proxies)} HTTPS-прокси")
    
    def _load(self, filepath: str):
        all_proxies = 0
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        all_proxies += 1
                        # Только https=True
                        if data.get('https') is True and data.get('addr') and ':' in data['addr']:
                            self.proxies.append({
                                'addr': data['addr'],
                                'country': data.get('country', '??')
                            })
                    except json.JSONDecodeError:
                        continue
            skipped = all_proxies - len(self.proxies)
            if skipped > 0:
                print(f"[ProxyManager AS] Пропущено HTTP-прокси: {skipped}")
        except FileNotFoundError:
            print(f"[ProxyManager AS] Файл {filepath} не найден")
    
    def _build_proxy_dict(self, proxy: Dict) -> Dict[str, str]:
        url = f"https://{proxy['addr']}"
        return {"http": url, "https": url}
    
    def _is_available(self, idx: int) -> bool:
        if idx in self.banned_until:
            if time.time() < self.banned_until[idx]:
                return False
            del self.banned_until[idx]
        if self.failure_count.get(idx, 0) >= PROXY_MAX_FAILURES:
            return False
        return True
    
    def get_next(self) -> Optional[Dict[str, str]]:
        """
        ИТЕРАТИВНЫЙ поиск с лимитом попыток — без рекурсии!
        """
        if not self.proxies:
            return None
        
        max_attempts = len(self.proxies) * 2  # Максимум 2 полных круга
        attempts = 0
        
        while attempts < max_attempts:
            idx = self.index % len(self.proxies)
            self.index = (self.index + 1) % len(self.proxies)
            attempts += 1
            
            if self._is_available(idx):
                proxy = self.proxies[idx]
                return self._build_proxy_dict(proxy)
            
            # Если прошли полный круг — сбрасываем баны один раз
            if attempts == len(self.proxies):
                if self.banned_until:
                    print("[ProxyManager AS] Сброс временных банов...")
                    self.banned_until.clear()
        
        # Все прокси исчерпаны
        print("[ProxyManager AS] ⚠️ Все прокси недоступны, работаем без прокси")
        return None
    
    def report_failure(self, proxy_dict: Optional[Dict[str, str]]):
        if not proxy_dict or not self.proxies:
            return
        
        url = proxy_dict.get('https', '')
        addr = url.replace('https://', '')
        
        for idx, p in enumerate(self.proxies):
            if p['addr'] == addr:
                self.failure_count[idx] = self.failure_count.get(idx, 0) + 1
                failures = self.failure_count[idx]
                
                if failures < PROXY_MAX_FAILURES:
                    self.banned_until[idx] = time.time() + 600
                    print(f"[ProxyManager AS] Прокси {addr} ошибка #{failures}, бан 10 мин")
                else:
                    print(f"[ProxyManager AS] Прокси {addr} удален (3 ошибки)")
                break


class RevenueCalculator:
    @staticmethod
    def estimate(category: str, ratings: int, period_days: int = PERIOD_DAYS) -> float:
        cfg = REVENUE_MULTIPLIERS
        ratio_min, ratio_max = cfg['ratios'].get(category, cfg['ratios']['DEFAULT'])
        arpu = cfg['arpu_android'].get(category, cfg['arpu_android']['DEFAULT'])
        arpu *= cfg.get('arpu_ios_multiplier', 1.4)
        retention = cfg['retention'].get(category, cfg['retention']['DEFAULT'])
        installs = ratings * random.uniform(ratio_min, ratio_max)
        mau = installs * retention
        months = period_days / 30.0
        revenue = mau * arpu * months
        return round(revenue, 2)


class AppStoreScraper:
    def __init__(self):
        self.state = StateManager()
        self.writer = ResultsWriter()
        self.proxy_mgr = ProxyManager()
        
        self.session_id = None
        self.tasks_completed = 0
        self.apps_saved = 0
        self.duplicates_skipped = 0
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        })
        
        progress = self.state.get_progress()
        print(f"\n[AS] Прогресс: {progress['completed_tasks']}/{progress['total_tasks']} ({progress['percent']:.1f}%)")
        print(f"[AS] Приложений в базе: {progress['apps_processed']}")
    
    def search_itunes(self, term: str, region: str, genre_id: int, max_retries: int = 3) -> List[Dict]:
        params = {
            'term': term,
            'country': region,
            'entity': 'software',
            'limit': APPS_PER_QUERY,
        }
        if genre_id:
            params['genreId'] = genre_id
        
        last_error = None
        
        for attempt in range(max_retries):
            proxy_dict = self.proxy_mgr.get_next()
            
            try:
                resp = self.session.get(
                    ITUNES_SEARCH_URL,
                    params=params,
                    proxies=proxy_dict,
                    timeout=15
                )
                resp.raise_for_status()
                return resp.json().get('results', [])
                
            except Exception as e:
                last_error = str(e)
                if any(x in last_error.lower() for x in ['proxy', 'timeout', 'connection', 'refused']):
                    self.proxy_mgr.report_failure(proxy_dict)
                    time.sleep(1)
                else:
                    break
        
        print(f"[AS] Поиск не удался: {str(last_error)[:80]}")
        return []
    
    def process_app(self, app: Dict, region: str, category: str) -> Optional[Dict]:
        app_id = str(app.get('trackId', ''))
        if not app_id:
            return None
        
        bundle_id = app.get('bundleId', '')
        
        if self.state.is_app_processed(app_id):
            self.duplicates_skipped += 1
            if self.duplicates_skipped % 50 == 0:
                print(f"[AS] Пропущено дубликатов: {self.duplicates_skipped}")
            return None
        
        rating = app.get('averageUserRating', 0)
        ratings_count = app.get('userRatingCount', 0) or app.get('userRatingCountForCurrentVersion', 0)
        
        if rating > MAX_RATING or rating == 0:
            return None
        
        est_revenue = RevenueCalculator.estimate(category, ratings_count, PERIOD_DAYS)
        
        if not (MIN_REVENUE <= est_revenue <= MAX_REVENUE):
            return None
        
        self.state.mark_app_processed(app_id, region, category)
        
        return {
            'Name': app.get('trackName', ''),
            'Store': 'App Store',
            'Rating': round(rating, 2),
            'Reviews': ratings_count,
            'Estimated_Revenue': est_revenue,
            'Period_Days': PERIOD_DAYS,
            'Region': region,
            'Category': category,
            'App_ID': app_id,
            'Bundle_ID': bundle_id,
            'Developer': app.get('artistName', ''),
            'Price': app.get('price', 0),
            'Currency': app.get('currency', 'USD'),
            'Content_Rating': app.get('contentAdvisoryRating', '')
        }
    
    def process_category_region(self, region: str, category: str) -> bool:
        global SHUTDOWN_REQUESTED
        
        queries = CATEGORY_QUERIES.get(category, [category])[:MAX_QUERIES_PER_CATEGORY]
        genre_id = AS_CATEGORY_IDS.get(category, '')
        
        for query in queries:
            if self.state.is_task_completed(region, category, query):
                continue
            
            if SHUTDOWN_REQUESTED:
                return False
            
            print(f"[AS] Поиск: {region}/{category}/'{query}'")
            
            apps = self.search_itunes(query, region, genre_id)
            apps_found = len(apps)
            apps_saved = 0
            
            for app in apps:
                if SHUTDOWN_REQUESTED:
                    break
                
                result = self.process_app(app, region, category)
                
                if result:
                    self.writer.add(result)
                    apps_saved += 1
                    self.apps_saved += 1
                    print(f"[AS] ✓ {result['Name'][:35]} | ${result['Estimated_Revenue']:,.0f}")
                
                time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
            
            self.state.mark_task_completed(region, category, query, apps_found, apps_saved)
            self.state.commit()
            self.tasks_completed += 1
            
            if SHUTDOWN_REQUESTED:
                return False
        
        return True
    
    def run(self):
        print(f"\n[AS] === СТАРТ === {len(REGIONS)} регионов, {len(CATEGORIES)} категорий")
        self.session_id = self.state.start_session()
        
        try:
            for region in REGIONS:
                for category in CATEGORIES:
                    if not self.process_category_region(region, category):
                        break
                if SHUTDOWN_REQUESTED:
                    break
            
            status = 'completed' if not SHUTDOWN_REQUESTED else 'interrupted'
            self.state.finish_session(self.tasks_completed, self.apps_saved, status)
            
        except Exception as e:
            print(f"[AS] Критическая ошибка: {e}")
            self.state.finish_session(self.tasks_completed, self.apps_saved, 'error')
            raise
        finally:
            self.writer.close()
            # НЕ закрываем state здесь — закроем в print_final_stats
    
    def print_final_stats(self):
        try:
            progress = self.state.get_progress()
            print(f"\n[AS] === ФИНИШ ===")
            print(f"[AS] Задач: {self.tasks_completed}, Приложений: {self.apps_saved}")
            print(f"[AS] Дубликатов пропущено: {self.duplicates_skipped}")
            print(f"[AS] Прогресс: {progress['percent']:.1f}%")
            print(f"[AS] Файл: {self.writer.filename}")
        finally:
            self.state.close()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--reset', action='store_true')
    parser.add_argument('--status', action='store_true')
    args = parser.parse_args()
    
    if args.status:
        state = StateManager()
        p = state.get_progress()
        print(f"Прогресс: {p['percent']:.1f}% ({p['completed_tasks']}/{p['total_tasks']})")
        print(f"Приложений: {p['apps_processed']}")
        state.close()
        sys.exit(0)
    
    if args.reset:
        state = StateManager()
        state.reset()
        if os.path.exists(RESULTS_CSV):
            os.remove(RESULTS_CSV)
        state.close()
        print("[AS] Сброшено")
        sys.exit(0)
    
    scraper = AppStoreScraper()
    scraper.run()
    scraper.print_final_stats()  # Отдельный вызов для корректного закрытия
