import asyncio
import aiohttp
import time
import os
import signal
from collections import defaultdict

# --- НАСТРОЙКИ ---
INPUT_FILE = "proxies_free.txt"
OUTPUT_FILE = "proxies_elite.txt"
CHECK_URL = "http://httpbin.org/get"
MAX_WORKERS = 50    # Немного снизил для стабильности на Pi
TIMEOUT = 10 

async def check_proxy(session, ip, port):
    proxy = f"{ip}:{port}"
    try:
        async with session.get(CHECK_URL, proxy=f"http://{proxy}", timeout=TIMEOUT) as resp:
            if resp.status == 200:
                data = await resp.json()
                origin = data.get('origin', '')
                headers = data.get('headers', {})
                if ',' in origin: return None
                bad_headers = ['Via', 'X-Forwarded-For', 'Proxy-Connection', 'Forwarded']
                if any(h in headers for h in bad_headers): return None
                return proxy
    except:
        pass
    return None

async def ip_worker(queue, session, counter):
    try:
        while True:
            item = await queue.get()
            if item is None: break
            
            ip, ports = item
            for port in ports:
                res = await check_proxy(session, ip, port)
                if res:
                    counter['results'].append(res)
                    with open(OUTPUT_FILE, "a") as f:
                        f.write(f"{res}\n")
                    break 
            
            counter['checked_ips'] += 1
            queue.task_done()
    except asyncio.CancelledError:
        # Это позволяет воркеру завершиться при отмене задач
        pass

async def monitor(total_ips, counter):
    try:
        start_time = time.time()
        while True:
            await asyncio.sleep(10)
            checked = counter['checked_ips']
            if checked == 0: continue
            speed = checked / (time.time() - start_time)
            rem_time = (total_ips - checked) / speed if speed > 0 else 0
            print(f"⏳ IP: {checked}/{total_ips} | Elite: {len(counter['results'])} | {speed:.1f} IP/сек | Ост: {int(rem_time/60)} мин.")
    except asyncio.CancelledError:
        pass

async def main():
    if not os.path.exists(INPUT_FILE):
        print("❌ Файл не найден")
        return

    # 1. Группировка
    ip_map = defaultdict(list)
    with open(INPUT_FILE, "r") as f:
        for line in f:
            clean = line.strip().replace('http://', '').replace('https://', '')
            if ':' in clean:
                parts = clean.split(':')
                if len(parts) >= 2: ip_map[parts[0]].append(parts[1])

    unique_ips = list(ip_map.items())
    total_ips = len(unique_ips)
    print(f"📊 Уникальных IP: {total_ips} | Потоков: {MAX_WORKERS}")

    queue = asyncio.Queue()
    for item in unique_ips: queue.put_nowait(item)

    counter = {'checked_ips': 0, 'results': []}
    connector = aiohttp.TCPConnector(limit=MAX_WORKERS, ssl=False, force_close=True)

    async with aiohttp.ClientSession(connector=connector) as session:
        workers = [asyncio.create_task(ip_worker(queue, session, counter)) for _ in range(MAX_WORKERS)]
        monitor_task = asyncio.create_task(monitor(total_ips, counter))

        try:
            # Основное ожидание
            await queue.join()
        except asyncio.CancelledError:
            print("\n⚠️  Отмена задач...")
        finally:
            # Чистим за собой
            for w in workers: w.cancel()
            monitor_task.cancel()
            await asyncio.gather(*workers, monitor_task, return_exceptions=True)

    print(f"\n✅ Завершено. Найдено: {len(counter['results'])}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Программа прервана пользователем (Ctrl+C).")
        # Python сам закроет потоки при выходе из блока try
