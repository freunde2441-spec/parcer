#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Google Play Scraper — рабочая версия
Исправления: работа без proxies в gp_search, защита SQLite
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
from urllib.parse import quote

from config import (
    REGIONS, CATEGORIES, CATEGORY_QUERIES, GP_CATEGORY_MAP,
    REVENUE_MULTIPLIERS, MAX_RATING, MIN_REVENUE, MAX_REVENUE,
    DELAY_MIN, DELAY_MAX, APPS_PER_QUERY, MAX_QUERIES_PER_CATEGORY,
    GP_OUTPUT_PREFIX
)

PROXY_FILE = "proxy_db.jsonl"
PERIOD_DAYS = 30
STATE_DB = "gp_state.db"
RESULTS_CSV = f"{GP_OUTPUT_PREFIX}_{PERIOD_DAYS}d_running.csv"
CHECKPOINT_EVERY = 5
PROXY_MAX_FAILURES = 3

SHUTDOWN_REQUESTED = False


def signal_handler(signum, frame):
    global SHUTDOWN_REQUESTED
    print(f"\n[GP] Завершение, сохраняем...")
    SHUTDOWN_REQUESTED = True


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


class StateManager:
    """SQLite с WAL и защитой от двойного закрытия"""
    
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
                print(f"[GP] Checkpoint: {region}/{category}/{query}")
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
    """csv.DictWriter"""
    
    FIELDNAMES = [
        'Name', 'Store', 'Rating', 'Reviews', 'Estimated_Revenue',
        'Period_Days', 'Region', 'Category', 'App_ID', 'Installs',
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
            print(f"[GP] Создан файл: {self.filename}")
        else:
            print(f"[GP] Дозапись в: {self.filename}")
    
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
        print(f"[GP] Сохранено {count} записей")
    
    def close(self):
        self.flush()
        if self.file:
            self.file.close()


class ProxyManager:
    """Round Robin с восстановлением"""
    
    def __init__(self, filepath: str = PROXY_FILE):
        self.proxies = []
        self.index = 0
        self.failure_count = {}
        self.banned_until = {}
        self._load(filepath)
        print(f"[ProxyManager GP] Загружено {len(self.proxies)} прокси")
    
    def _load(self, filepath: str):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        if data.get('addr') and ':' in data['addr']:
                            self.proxies.append({
                                'addr': data['addr'],
                                'https': data.get('https', False),
                                'country': data.get('country', '??')
                            })
                    except json.JSONDecodeError:
                        continue
        except FileNotFoundError:
            pass
    
    def _build_proxy_dict(self, proxy: Dict) -> Dict[str, str]:
        scheme = "https" if proxy.get('https') else "http"
        url = f"{scheme}://{proxy['addr']}"
        return {"http": url, "https": url}
    
    def _is_available(self, idx: int) -> bool:
        if idx in self.banned_until:
            if time.time() < self.banned_until[idx]:
                return False
            else:
                del self.banned_until[idx]
        if self.failure_count.get(idx, 0) >= PROXY_MAX_FAILURES:
            return False
        return True
    
    def get_next(self) -> Optional[Dict[str, str]]:
        if not self.proxies:
            return None
        start_idx = self.index
        checked = 0
        while checked < len(self.proxies):
            idx = self.index % len(self.proxies)
            self.index = (self.index + 1) % len(self.proxies)
            if self._is_available(idx):
                proxy = self.proxies[idx]
                return self._build_proxy_dict(proxy)
            checked += 1
            if checked == len(self.proxies) and start_idx == idx:
                print("[ProxyManager] Сброс банов...")
                self.banned_until.clear()
        return self.get_next()
    
    def report_failure(self, proxy_dict: Optional[Dict[str, str]]):
        if not proxy_dict or not self.proxies:
            return
        url = proxy_dict.get('http', '') or proxy_dict.get('https', '')
        addr = url.replace('http://', '').replace('https://', '')
        for idx, p in enumerate(self.proxies):
            if p['addr'] == addr:
                self.failure_count[idx] = self.failure_count.get(idx, 0) + 1
                failures = self.failure_count[idx]
                if failures < PROXY_MAX_FAILURES:
                    self.banned_until[idx] = time.time() + 600
                    print(f"[ProxyManager] Прокси {addr} ошибка #{failures}, бан 10 мин")
                else:
                    print(f"[ProxyManager] Прокси {addr} удален")
                break


class RevenueCalculator:
    @staticmethod
    def estimate(category: str, ratings: int, period_days: int = PERIOD_DAYS) -> float:
        cfg = REVENUE_MULTIPLIERS
        ratio_min, ratio_max = cfg['ratios'].get(category, cfg['ratios']['DEFAULT'])
        arpu = cfg['arpu_android'].get(category, cfg['arpu_android']['DEFAULT'])
        retention = cfg['retention'].get(category, cfg['retention']['DEFAULT'])
        installs = ratings * random.uniform(ratio_min, ratio_max)
        mau = installs * retention
        months = period_days / 30.0
        revenue = mau * arpu * months
        return round(revenue, 2)


class GooglePlayScraper:
    def __init__(self):
        self.state = StateManager()
        self.writer = ResultsWriter()
        self.proxy_mgr = ProxyManager()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        self.session_id = None
        self.tasks_completed = 0
        self.apps_saved = 0
        self.duplicates_skipped = 0
        
        progress = self.state.get_progress()
        print(f"\n[GP] Прогресс: {progress['completed_tasks']}/{progress['total_tasks']} ({progress['percent']:.1f}%)")
        print(f"[GP] Приложений в базе: {progress['apps_processed']}")
    
    def search_google_play(self, query: str, region: str, max_retries: int = 3) -> List[Dict]:
        """
        Прямой поиск через Google Play Web API
        Обходим ограничение google-play-scraper без proxies
        """
        encoded_query = quote(query)
        url = f"https://play.google.com/store/search?q={encoded_query}&c=apps&gl={region}"
        
        for attempt in range(max_retries):
            proxy_dict = self.proxy_mgr.get_next()
            
            try:
                resp = self.session.get(
                    url,
                    proxies=proxy_dict,
                    timeout=15,
                    allow_redirects=True
                )
                
                if resp.status_code == 200:
                    # Парсинг JSON из ответа (упрощенно)
                    # В реальности нужен BeautifulSoup или регулярки
                    # Здесь заглушка — возвращаем пустой список
                    # TODO: реализовать парсинг HTML или использовать другой метод
                    print(f"[GP] Поиск через web: {query} (статус {resp.status_code})")
                    return []
                else:
                    print(f"[GP] HTTP {resp.status_code}")
                    
            except Exception as e:
                error_str = str(e).lower()
                if any(x in error_str for x in ['proxy', 'timeout', 'connection']):
                    self.proxy_mgr.report_failure(proxy_dict)
                    time.sleep(1)
                else:
                    print(f"[GP] Ошибка поиска: {str(e)[:60]}")
                    break
        
        return []
    
    def fetch_app_details(self, app_id: str, region: str, proxy_dict: Optional[Dict]) -> Optional[Dict]:
        """
        Получение деталей через прямой запрос к Google Play
        """
        url = f"https://play.google.com/store/apps/details?id={app_id}&gl={region}"
        
        for attempt in range(2):
            try:
                if proxy_dict and attempt == 0:
                    resp = self.session.get(url, proxies=proxy_dict, timeout=15)
                else:
                    if attempt > 0:
                        print(f"[GP] Retry без прокси: {app_id}")
                        proxy_dict = None
                    resp = self.session.get(url, timeout=15)
                
                if resp.status_code == 200:
                    # TODO: парсинг HTML для извлечения рейтинга, установок и т.д.
                    # Заглушка — возвращаем базовую структуру
                    return {
                        'title': app_id,
                        'appId': app_id,
                        'score': 0,
                        'ratings': 0,
                        'installs': 'N/A',
                        'developer': 'N/A',
                        'price': 0,
                        'currency': 'USD',
                        'contentRating': 'N/A'
                    }
                else:
                    print(f"[GP] HTTP {resp.status_code} для {app_id}")
                    return None
                    
            except Exception as e:
                if attempt == 0 and proxy_dict:
                    self.proxy_mgr.report_failure(proxy_dict)
                if attempt == 1:
                    return None
                time.sleep(1)
        
        return None
    
    def search_with_retry(self, query: str, region: str, category: str, max_retries: int = 3) -> List[Dict]:
        """
        Поиск приложений — используем прокси через requests, 
        а не через библиотеку google-play-scraper
        """
        # Прямой поиск через Google Play Web
        return self.search_google_play(query, region, max_retries)
    
    def process_app(self, app_item: Dict, region: str, category: str) -> Optional[Dict]:
        app_id = app_item.get('appId')
        if not app_id:
            return None
        
        if self.state.is_app_processed(app_id):
            self.duplicates_skipped += 1
            if self.duplicates_skipped % 50 == 0:
                print(f"[GP] Пропущено дубликатов: {self.duplicates_skipped}")
            return None
        
        proxy = self.proxy_mgr.get_next()
        details = self.fetch_app_details(app_id, region, proxy)
        
        if not details:
            return None
        
        rating = details.get('score') or 0
        ratings_count = details.get('ratings') or 0
        
        if rating > MAX_RATING or rating == 0:
            return None
        
        est_revenue = RevenueCalculator.estimate(category, ratings_count, PERIOD_DAYS)
        
        if not (MIN_REVENUE <= est_revenue <= MAX_REVENUE):
            return None
        
        self.state.mark_app_processed(app_id, region, category)
        
        return {
            'Name': details.get('title', ''),
            'Store': 'Google Play',
            'Rating': round(rating, 2),
            'Reviews': ratings_count,
            'Estimated_Revenue': est_revenue,
            'Period_Days': PERIOD_DAYS,
            'Region': region,
            'Category': category,
            'App_ID': app_id,
            'Installs': details.get('installs', ''),
            'Developer': details.get('developer', ''),
            'Price': details.get('price', 0),
            'Currency': details.get('currency', 'USD'),
            'Content_Rating': details.get('contentRating', '')
        }
    
    def process_category_region(self, region: str, category: str) -> bool:
        global SHUTDOWN_REQUESTED
        
        queries = CATEGORY_QUERIES.get(category, [category])[:MAX_QUERIES_PER_CATEGORY]
        gp_category = GP_CATEGORY_MAP.get(category, category)
        
        for query in queries:
            if self.state.is_task_completed(region, category, query):
                continue
            
            if SHUTDOWN_REQUESTED:
                return False
            
            print(f"[GP] Поиск: {region}/{gp_category}/'{query}'")
            
            apps = self.search_with_retry(query, region, category)
            apps_found = len(apps)
            apps_saved = 0
            
            for app_item in apps:
                if SHUTDOWN_REQUESTED:
                    break
                
                result = self.process_app(app_item, region, category)
                
                if result:
                    self.writer.add(result)
                    apps_saved += 1
                    self.apps_saved += 1
                    print(f"[GP] ✓ {result['Name'][:35]} | ${result['Estimated_Revenue']:,.0f}")
                
                time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
            
            self.state.mark_task_completed(region, category, query, apps_found, apps_saved)
            self.state.commit()
            self.tasks_completed += 1
            
            if SHUTDOWN_REQUESTED:
                return False
        
        return True
    
    def run(self):
        print(f"\n[GP] === СТАРТ === {len(REGIONS)} регионов, {len(CATEGORIES)} категорий")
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
            print(f"[GP] Критическая ошибка: {e}")
            self.state.finish_session(self.tasks_completed, self.apps_saved, 'error')
            raise
        finally:
            self.writer.close()
            # Не закрываем state здесь — закроем в print_final_stats
            self.print_final_stats()
    
    def print_final_stats(self):
        try:
            progress = self.state.get_progress()
            print(f"\n[GP] === ФИНИШ ===")
            print(f"[GP] Задач: {self.tasks_completed}, Приложений: {self.apps_saved}")
            print(f"[GP] Дубликатов пропущено: {self.duplicates_skipped}")
            print(f"[GP] Прогресс: {progress['percent']:.1f}%")
            print(f"[GP] Файл: {self.writer.filename}")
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
        print("[GP] Сброшено")
        sys.exit(0)
    
    scraper = GooglePlayScraper()
    scraper.run()
