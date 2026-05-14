import asyncio
import aiohttp
import json
import time
import os
import sys
from collections import Counter

# --- НАСТРОЙКИ ---
DEFAULT_INPUT = 'proxies_elite.txt'
DEFAULT_DB = 'proxy_db.jsonl'
CONCURRENCY_LIMIT = 20 
TIMEOUT_SECONDS = 15
MY_IP_SERVICE = 'https://api.ipify.org?format=json'
CHECK_URL = 'http://ip-api.com/json/?fields=status,message,countryCode,proxy,query'

async def get_my_real_ip():
    """Определяет твой IP для анализа анонимности."""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(MY_IP_SERVICE, timeout=10) as resp:
                data = await resp.json() 
                my_ip = data.get('ip')
                print(f"\n[OK] Ваш реальный IP: {my_ip}")
                return my_ip
    except Exception as e:
        print(f"\n[!] Ошибка определения IP: {e}")
        return "unknown"

def load_base_proxies(db_path):
    """Извлекает адреса из существующей базы."""
    proxies = []
    if not os.path.exists(db_path): return proxies
    with open(db_path, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line)
                proxies.append(data['addr'])
            except: continue
    return proxies

async def check_proxy(session, proxy_addr, stats, progress, my_real_ip):
    proxy_url = f"http://{proxy_addr}"
    start_time = time.time()
    is_https = False
    try:
        # 1. Проверка HTTPS
        try:
            async with session.get('https://httpbin.org/ip', proxy=proxy_url, timeout=8) as resp:
                is_https = (resp.status == 200)
        except: pass

        # 2. Основная проверка
        async with session.get(CHECK_URL, proxy=proxy_url, timeout=TIMEOUT_SECONDS) as resp:
            if resp.status == 200:
                data = await resp.json()
                if data.get('status') == 'success':
                    out_ip = data.get('query')
                    # Анонимность
                    if out_ip == my_real_ip: anon = "transparent"
                    elif out_ip != proxy_addr.split(':')[0]: anon = "elite"
                    else: anon = "high"
                    
                    res = {
                        "addr": proxy_addr,
                        "host": out_ip,
                        "country": data.get('countryCode', '??'),
                        "https": is_https,
                        "anonymity": anon,
                        "lat": round(time.time() - start_time, 2),
                        "ts": int(time.time())
                    }
                    stats['countries'][res['country']] += 1
                    stats['anonymity'][anon] += 1
                    if is_https: stats['https_count'] += 1
                    return res
            stats['dead_reasons'][f'HTTP {resp.status}'] += 1
    except asyncio.TimeoutError: stats['dead_reasons']['Timeout'] += 1
    except Exception: stats['dead_reasons']['Conn_Error'] += 1
    finally:
        progress['current'] += 1
        curr, total = progress['current'], progress['total']
        sys.stdout.write(f"\r>>> Прогресс: {curr}/{total} | Найдено живых: {len(stats['buffer'])} | Ошибок: {sum(stats['dead_reasons'].values())} ")
        sys.stdout.flush()
    return None

async def main():
    start_t = time.time()
    
    # Подхватываем аргументы командной строки
    input_file = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
    db_file = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_DB

    my_ip = await get_my_real_ip()

    # 1. Собираем всех: и новых, и старых
    old_base = load_base_proxies(db_file)
    new_candidates = []
    if os.path.exists(input_file):
        with open(input_file, 'r', encoding='utf-8') as f:
            new_candidates = [p.strip() for p in f.read().splitlines() if p.strip()]

    # Объединяем в уникальный список
    to_check = list(set(old_base + new_candidates))
    
    print(f"--- АНАЛИЗАТОР ЗАПУЩЕН ---")
    print(f"Новых кандидатов: {len(new_candidates)}")
    print(f"Прокси в базе:    {len(old_base)}")
    print(f"Всего к проверке: {len(to_check)}")
    print("-" * 30)

    if not to_check:
        print("Списки пусты. Нечего проверять.")
        return

    stats = {
        'buffer': [], 'dead_reasons': Counter(), 
        'countries': Counter(), 'anonymity': Counter(), 'https_count': 0
    }
    progress = {'current': 0, 'total': len(to_check)}

    # 2. Асинхронная проверка всех скопом
    async with aiohttp.ClientSession() as session:
        sem = asyncio.Semaphore(CONCURRENCY_LIMIT)
        async def worker(addr):
            async with sem:
                res = await check_proxy(session, addr, stats, progress, my_ip)
                if res: stats['buffer'].append(res)
        await asyncio.gather(*(worker(p) for p in to_check))

    # 3. ПЕРЕЗАПИСЬ БАЗЫ (Оставляем только выживших)
    if stats['buffer']:
        output = "\n".join([json.dumps(r, ensure_ascii=False) for r in stats['buffer']]) + "\n"
        with open(db_file, 'w', encoding='utf-8') as f:
            f.write(output)

    # 4. ФИНАЛЬНЫЙ ОТЧЕТ
    duration = round(time.time() - start_t, 1)
    print("\n\n" + "="*55)
    print(f"ФИНАЛЬНЫЙ ОТЧЕТ ПО БАЗЕ: {db_file}")
    print("="*55)
    print(f"Общее количество:   {len(to_check)}")
    print(f"ВЫЖИЛО (в базе):    {len(stats['buffer'])}")
    print(f"УДАЛЕНО (мертвых):  {sum(stats['dead_reasons'].values())}")
    print("-" * 55)
    print("ПРИЧИНЫ СМЕРТИ:")
    for reason, count in stats['dead_reasons'].most_common():
        print(f"  - {reason:<20}: {count}")
    print("-" * 55)
    print("КАЧЕСТВО ТЕКУЩЕЙ БАЗЫ:")
    print(f"  - Elite/High:       {stats['anonymity']['elite'] + stats['anonymity']['high']}")
    print(f"  - HTTPS поддержка:  {stats['https_count']}")
    print(f"  - География (Top3): {dict(stats['countries'].most_common(3))}")
    print("-" * 55)
    print(f"Время выполнения:   {duration} сек.")
    print("="*55)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n[!] Прервано. База не обновлена.")
