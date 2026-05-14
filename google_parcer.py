import asyncio
import json
import time
import random
import os
import logging
import config  # Твой файл конфигурации
from google_play_scraper import search, app as get_app_details

# --- НАСТРОЙКА ЛОГИРОВАНИЯ ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("gp_scraper.log"),
        logging.StreamHandler()
    ]
)

OUTPUT_FILE = "gp_discovery_results.jsonl"
BATCH_SIZE = 10 

class Stats:
    def __init__(self):
        self.total_requests = 0
        self.success_count = 0
        self.apps_saved = 0
        self.errors = 0
        self.start_time = time.time()

stats = Stats()

def flush_to_disk(buffer):
    if not buffer: return
    try:
        with open(OUTPUT_FILE, 'a', encoding='utf-8') as f:
            for item in buffer:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
        buffer.clear()
    except Exception as e:
        logging.error(f"Ошибка записи: {e}")

async def fetch_google_play(region, category, query, buffer):
    """
    Парсинг Google Play. 
    Примечание: google-play-scraper — синхронная библиотека, 
    поэтому мы запускаем её в потоке, чтобы не блокировать event loop.
    """
    stats.total_requests += 1
    
    try:
        # Эмулируем задержку
        await asyncio.sleep(random.uniform(config.DELAY_MIN, config.DELAY_MAX))
        
        # Запускаем поиск в отдельном потоке
        # lang и country берем из региона (например 'us', 'ru')
        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(None, lambda: search(
            query,
            lang=config.LANG_MAP.get(region, 'en'),
            country=region,
            n_hits=config.APPS_PER_QUERY
        ))

        if not results:
            return False

        for item in results:
            rating = item.get("score", 0)
            
            # Фильтр по рейтингу из твоего конфига
            if rating > config.MAX_RATING: 
                continue
            
            res = {
                "name": item.get("title"),
                "bundle_id": item.get("appId"), # В GP это appId
                "rating": rating,
                "reviews": None, # search() не отдает кол-во отзывов, нужно делать доп. запрос
                "developer": item.get("developer"),
                "region": region,
                "category": category,
                "query": query,
                "ts": int(time.time())
            }
            buffer.append(res)
            stats.apps_saved += 1
            
            if len(buffer) >= BATCH_SIZE:
                flush_to_disk(buffer)
                logging.info(f"💾 Сохранено {BATCH_SIZE} приложений из Google Play.")

        stats.success_count += 1
        return True

    except Exception as e:
        stats.errors += 1
        logging.error(f"❌ Ошибка при поиске '{query}' в {region}: {e}")
        return False

async def main():
    buffer = []
    logging.info(f"🚀 Старт GP Scraper. Регионов: {len(config.REGIONS)}")

    try:
        for region in config.REGIONS:
            for category, queries in config.CATEGORY_QUERIES.items():
                # Ограничиваем кол-во запросов как в твоем исходнике
                selected_queries = queries[:config.MAX_QUERIES_PER_CATEGORY]
                
                for q in selected_queries:
                    success = await fetch_google_play(region, category, q, buffer)
                    if not success:
                        logging.warning(f"⚠️ Пусто или ошибка: {region}/{q}")
    
    finally:
        if buffer:
            flush_to_disk(buffer)
            logging.info("💾 Финальный буфер сохранен.")

    # --- СТАТИСТИКА ---
    duration = int(time.time() - stats.start_time)
    logging.info(f"""
==================================================
📊 ИТОГОВАЯ СТАТИСТИКА (GOOGLE PLAY):
--------------------------------------------------
Всего запросов:         {stats.total_requests}
Успешных циклов:        {stats.success_count}
Ошибок:                 {stats.errors}
Приложений сохранено:   {stats.apps_saved}
Время работы:           {duration} сек.
==================================================
""")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("⏹ Скрипт остановлен.")
