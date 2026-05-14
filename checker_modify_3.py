import asyncio
import aiohttp
import time
import os
import sys
import argparse

# --- НАСТРОЙКИ ---
INPUT_FILE = "proxies_free.txt"
OUTPUT_FILE = "proxies_elite.txt"
CHECK_URL = "http://httpbin.org/get"
MAX_WORKERS = 40
TIMEOUT = 5 
REPORT_INTERVAL = 15

async def check_proxy(session, proxy):
    try:
        async with session.get(CHECK_URL, proxy=f"http://{proxy}", timeout=aiohttp.ClientTimeout(total=TIMEOUT)) as resp:
            if resp.status == 200:
                data = await resp.json()
                bad_headers = {'via', 'x-forwarded-for', 'proxy-connection', 'forwarded'}
                headers = {h.lower() for h in data.get('headers', {})}
                if any(bh in headers for bh in bad_headers): return False
                if ',' in data.get('origin', ''): return False
                return True
    except: pass
    return False

async def worker(queue, session, counter):
    while True:
        item = await queue.get()
        if item is None: break
        ip, ports, line_count = item # Добавляем line_count для статистики
        
        found_any = False
        for port in ports:
            counter['total_requests'] += 1
            if await check_proxy(session, f"{ip}:{port}"):
                with open(OUTPUT_FILE, "a") as f:
                    f.write(f"{ip}:{port}\n")
                counter['found'] += 1
                found_any = True
                break
        
        counter['checked_lines'] += line_count
        counter['checked_ips'] += 1
        queue.task_done()

async def logger_task(counter, total_lines, offset_lines):
    start_time = time.time()
    while True:
        await asyncio.sleep(REPORT_INTERVAL)
        checked_lines = counter['checked_lines']
        if checked_lines == 0: continue
        
        elapsed = time.time() - start_time
        curr_total = checked_lines + offset_lines
        percent = (curr_total / total_lines * 100) if total_lines > 0 else 0
        
        # Скорость по строкам
        speed = checked_lines / elapsed
        rem_lines = total_lines - curr_total
        eta_min = (rem_lines / speed / 60) if speed > 0 else 0
        
        print(f"📊 [{percent:6.2f}%] | Стр: {curr_total}/{total_lines} | IP: +{counter['checked_ips']} | Elite: {counter['found']} | {speed:.1f} стр/сек")

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()

    if not os.path.exists(INPUT_FILE): return

    # 1. СЧИТАЕМ СТРОКИ (Единый эталон)
    print("📏 Анализ файла (подсчет строк)...")
    with open(INPUT_FILE, "rb") as f:
        total_lines = sum(1 for _ in f)

    # 2. ПОИСК ЯКОРЯ
    anchor_ip = None
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r") as f:
            lines = f.readlines()
            if len(lines) >= 2: anchor_ip = lines[-2].split(':')[0]
            elif lines: anchor_ip = lines[-1].split(':')[0]

    f_input = open(INPUT_FILE, "r")
    offset_lines = 0
    if args.resume and anchor_ip:
        print(f"⚓ Поиск якоря: {anchor_ip}...")
        for line in f_input:
            offset_lines += 1
            if anchor_ip in line:
                print(f"✅ Найдено на строке {offset_lines}")
                break
    else:
        print("🚀 Старт с начала файла.")

    # 3. ПРОВЕРКА
    counter = {'checked_lines': 0, 'checked_ips': 0, 'found': 0, 'total_requests': 0}
    queue = asyncio.Queue(maxsize=200)
    
    connector = aiohttp.TCPConnector(limit=MAX_WORKERS, force_close=True, use_dns_cache=True)
    async with aiohttp.ClientSession(connector=connector) as session:
        workers = [asyncio.create_task(worker(queue, session, counter)) for _ in range(MAX_WORKERS)]
        log = asyncio.create_task(logger_task(counter, total_lines, offset_lines))

        current_ip, current_ports, group_size = None, [], 0
        for line in f_input:
            parts = line.strip().split(':')
            if len(parts) < 2: continue
            ip, port = parts[0], parts[1]

            if ip != current_ip:
                if current_ip:
                    await queue.put((current_ip, current_ports, group_size))
                current_ip, current_ports, group_size = ip, [port], 1
            else:
                current_ports.append(port)
                group_size += 1

        if current_ip:
            await queue.put((current_ip, current_ports, group_size))

        await queue.join()
        for _ in range(MAX_WORKERS): await queue.put(None)
        await asyncio.gather(*workers)
        log.cancel()
    
    f_input.close()

    # 4. ОТЧЕТ
    print(f"\n{'='*60}\n🏁 ЗАВЕРШЕНО")
    print(f"📈 Всего строк: {total_lines}")
    print(f"⏭ Пропущено:   {offset_lines}")
    print(f"🧪 Проверено:   {counter['checked_lines']} строк ({counter['checked_ips']} IP)")
    print(f"✨ Найдено:     {counter['found']} Elite IP")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(main())
