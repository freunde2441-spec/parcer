import asyncio
import aiohttp
import json
import time
import random
import os
import logging
import config  # Твой файл конфигурации

# --- НАСТРОЙКА ЛОГИРОВАНИЯ ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("scraper.log"),
        logging.StreamHandler()
    ]
)

OUTPUT_FILE = "as_discovery_results.jsonl"
BATCH_SIZE = 10  # Запись каждые 10 хороших ответов

class Stats:
    def __init__(self):
        self.total_requests = 0
        self.success_count = 0
        self.error_429_count = 0
        self.network_errors = 0
        self.apps_saved = 0
        self.start_time = time.time()

stats = Stats()

def load_proxies():
    """Загрузка только Elite HTTPS прокси из базы данных."""
    proxies = []
    db_file = "proxy_db.jsonl"
    
    if not os.path.exists(db_file):
        logging.error(f" файл базы {db_file} не найден!")
        return []

    with open(db_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                p = json.loads(line)
                # Проверяем ТРИ условия:
                # 1. Анонимность (high или elite)
                # 2. Пометка https должна быть True
                # 3. Наличие самого адреса
                is_anonymous = p.get('anonymity') in ['elite', 'high']
                is_https = p.get('https') is True
                
                if is_anonymous and is_https:
                    proxies.append(p['addr'])
            except json.JSONDecodeError:
                continue

    if not proxies:
        logging.warning("⚠️ В базе НЕТ прокси с поддержкой HTTPS. Apple Store будет выдавать ошибки.")
    else:
        logging.info(f"✅ Загружено HTTPS прокси: {len(proxies)}")
        
    return proxies

def flush_to_disk(buffer):
    """Безопасная запись пачки данных на диск."""
    if not buffer: return
    try:
        with open(OUTPUT_FILE, 'a', encoding='utf-8') as f:
            for item in buffer:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
            f.flush()
        buffer.clear()
    except Exception as e:
        logging.error(f"Критическая ошибка записи на диск: {e}")

async def fetch_itunes(session, region, category, query, proxies, buffer):
    url = "https://itunes.apple.com/search"
    genre_id = config.AS_CATEGORY_IDS.get(category)
    params = {
        "term": query, "country": region, "entity": "software",
        "limit": config.APPS_PER_QUERY, "genreId": genre_id
    }
    
    for attempt in range(5):  # 5 попыток со сменой прокси
        stats.total_requests += 1
        proxy = random.choice(proxies) if proxies else None
        proxy_url = f"http://{proxy}" if proxy else None
        
        try:
            # Задержка из конфига
            await asyncio.sleep(random.uniform(config.DELAY_MIN, config.DELAY_MAX))
            
            async with session.get(url, params=params, proxy=proxy_url, timeout=15) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results = data.get('results', [])
                    
                    for item in results:
                        rating = item.get("averageUserRating", 0)
                        # Фильтр из конфига
                        if rating > config.MAX_RATING: continue
                        
                        res = {
                            "name": item.get("trackName"),
                            "bundle_id": item.get("bundleId"),
                            "rating": rating,
                            "reviews": item.get("userRatingCount", 0),
                            "region": region,
                            "category": category,
                            "ts": int(time.time())
                        }
                        buffer.append(res)
                        stats.apps_saved += 1
                        
                        # ЗАПИСЬ КАЖДЫЕ 10 ОТВЕТОВ
                        if len(buffer) >= BATCH_SIZE:
                            flush_to_disk(buffer)
                            logging.info(f"💾 Пакет {BATCH_SIZE} шт. записан на диск.")

                    stats.success_count += 1
                    return True
                
                elif resp.status == 429:
                    stats.error_429_count += 1
                    logging.warning(f"⚠️ 429 Limit ({proxy}). Меняем прокси и ждем...")
                    await asyncio.sleep(30) # Пауза перед сменой прокси
                else:
                    logging.error(f"❌ Ошибка API {resp.status} на прокси {proxy}")
                    
        except Exception as e:
            stats.network_errors += 1
            logging.debug(f"Сетевой сбой на {proxy}: {str(e)[:50]}")
            # Смена прокси происходит автоматически на следующей итерации цикла
            
    return False

async def main():
    buffer = []
    proxies = load_proxies()
    logging.info(f"🚀 Старт. Регионов: {len(config.REGIONS)}, Прокси: {len(proxies)}")

    connector = aiohttp.TCPConnector(limit=2)
    async with aiohttp.ClientSession(connector=connector) as session:
        try:
            for region in config.REGIONS:
                for category, queries in config.CATEGORY_QUERIES.items():
                    # Берем только часть запросов из конфига
                    for q in queries[:config.MAX_QUERIES_PER_CATEGORY]:
                        success = await fetch_itunes(session, region, category, q, proxies, buffer)
                        if not success:
                            logging.error(f"🛑 Не удалось получить данные: {region}/{category}/{q}")
        
        finally:
            # ФИНАЛЬНЫЙ СБРОС ОСТАТКОВ
            if buffer:
                flush_to_disk(buffer)
                logging.info("💾 Финальный буфер сохранен.")

    # --- СТАТИСТИКА ---
    duration = int(time.time() - stats.start_time)
    logging.info(f"""
==================================================
📊 ИТОГОВАЯ СТАТИСТИКА:
--------------------------------------------------
Всего запросов к API:   {stats.total_requests}
Успешных циклов:        {stats.success_count}
Ошибок 429 (Лимит):     {stats.error_429_count}
Сетевых сбоев:          {stats.network_errors}
Приложений сохранено:   {stats.apps_saved}
Время работы:           {duration} сек.
==================================================
""")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("⏹ Скрипт остановлен пользователем.")
