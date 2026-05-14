import asyncio
import aiohttp
import time
import os

# --- НАСТРОЙКИ ---
INPUT_FILE = "proxies_free.txt"
OUTPUT_FILE = "proxies_elite.txt"
CHECK_URL = "http://httpbin.org/get"
MAX_WORKERS = 150 
TIMEOUT = 10 
REPORT_INTERVAL = 15 # Отчет каждые 15 секунд, чтобы не скучать

async def check_proxy(session, proxy):
    try:
        async with session.get(CHECK_URL, proxy=f"http://{proxy}", timeout=TIMEOUT) as resp:
            if resp.status == 200:
                data = await resp.json()
                if ',' in data.get('origin', ''): return False
                bad = ['Via', 'X-Forwarded-For', 'Proxy-Connection', 'Forwarded']
                if any(h in data.get('headers', {}) for h in bad): return False
                return True
    except:
        pass
    return False

async def worker(queue, session, counter):
    while True:
        item = await queue.get()
        if item is None: break
        ip, ports = item
        for port in ports:
            if await check_proxy(session, f"{ip}:{port}"):
                with open(OUTPUT_FILE, "a") as f:
                    f.write(f"{ip}:{port}\n")
                counter['found'] += 1
                break 
        counter['checked'] += 1
        queue.task_done()

async def logger(counter, total_to_check, start_offset):
    start_time = time.time()
    total_total = total_to_check + start_offset
    print(f"\n{'='*50}\n📡 ПРОВЕРКА ПОШЛА (Потоков: {MAX_WORKERS})\n{'='*50}")

    while True:
        await asyncio.sleep(REPORT_INTERVAL)
        checked_now = counter['checked']
        if checked_now == 0: 
            print("⏳ Ожидание первых ответов от воркеров...")
            continue
        
        elapsed = time.time() - start_time
        speed = checked_now / elapsed
        current_total = checked_now + start_offset
        percent = (current_total / total_total) * 100
        rem_ips = total_to_check - checked_now
        rem_min = int(rem_ips / speed / 60) if speed > 0 else 0
        
        print(f"📊 [ {percent:6.2f}% ] | IP: {current_total}/{total_total} | Elite: {counter['found']} | {speed:.1f} IP/сек")

async def main():
    if not os.path.exists(INPUT_FILE): return

    # 1. Поиск последнего IP для возобновления
    last_ip = None
    if os.path.exists(OUTPUT_FILE) and os.path.getsize(OUTPUT_FILE) > 0:
        with open(OUTPUT_FILE, "r") as f:
            lines = f.readlines()
            if lines: last_ip = lines[-1].strip().split(':')[0]

    # 2. Быстрый подсчет общего кол-ва строк
    print("📏 Анализ файла...")
    with open(INPUT_FILE, "rb") as f:
        total_lines = sum(1 for _ in f)

    # Очередь строго 100 — чтобы Pi не упала
    queue = asyncio.Queue(maxsize=100) 
    counter = {'checked': 0, 'found': 0}
    connector = aiohttp.TCPConnector(limit=MAX_WORKERS, ssl=False, force_close=True)

    async with aiohttp.ClientSession(connector=connector) as session:
        workers = [asyncio.create_task(worker(queue, session, counter)) for _ in range(MAX_WORKERS)]
        
        processed_before = 0
        with open(INPUT_FILE, "r") as f:
            if last_ip:
                print(f"🔍 Пропуск уже проверенных до: {last_ip}")
                for line in f:
                    processed_before += 1
                    if last_ip in line: break
                    if processed_before % 20000 == 0:
                        print(f"   ...промотано {processed_before} строк")

            total_to_check = total_lines - processed_before
            log_task = asyncio.create_task(logger(counter, total_to_check, processed_before))

            # Читаем и сразу отдаем в работу (не более 100 штук в очереди)
            current_ip, current_ports = None, []
            for line in f:
                parts = line.strip().split(':')
                if len(parts) < 2: continue
                ip, port = parts[0], parts[1]

                if ip != current_ip:
                    if current_ip:
                        # Если очередь полна (100), этот await заставит скрипт ждать
                        await queue.put((current_ip, current_ports))
                    current_ip, current_ports = ip, [port]
                else:
                    current_ports.append(port)

            if current_ip: await queue.put((current_ip, current_ports))

            await queue.join()
            for _ in range(MAX_WORKERS): await queue.put(None)
            await asyncio.gather(*workers)
            log_task.cancel()

    # 3. Финальное расширение
    print(f"\n{'='*50}\n📦 РАСШИРЯЕМ ПОРТЫ ДЛЯ ELITE IP...\n{'='*50}")
    elite_ips = set()
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r") as f:
            for line in f: 
                p = line.split(':')
                if p: elite_ips.add(p[0].strip())
    
    with open(OUTPUT_FILE + ".tmp", "w") as fout, open(INPUT_FILE, "r") as fin:
        for line in fin:
            ip = line.split(':')[0].strip()
            if ip in elite_ips:
                fout.write(line)
    os.replace(OUTPUT_FILE + ".tmp", OUTPUT_FILE)
    print("✅ ГОТОВО.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Прервано. Прогресс в elite файле.")
