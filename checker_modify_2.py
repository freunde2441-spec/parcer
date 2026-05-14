import asyncio
import aiohttp
import time
import os

# --- НАСТРОЙКИ ---
INPUT_FILE = "proxies_free.txt"
OUTPUT_FILE = "proxies_elite.txt"
CHECK_URL = "http://httpbin.org/get"
MAX_WORKERS = 100 # Оптимально для Raspberry Pi
TIMEOUT = 10 
REPORT_INTERVAL = 15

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
        
        found_any_port = False
        for port in ports:
            if await check_proxy(session, f"{ip}:{port}"):
                # Сохраняем сразу, чтобы не потерять при сбое
                with open(OUTPUT_FILE, "a") as f:
                    f.write(f"{ip}:{port}\n")
                if not found_any_port:
                    counter['found'] += 1
                    found_any_port = True
                # Не прерываем (break), если хотим проверить ВСЕ порты этого IP
                # Но в данной логике "Elite IP" — это статус самого IP, 
                # поэтому оставляем break для экономии ресурсов
                break 
        
        counter['checked'] += 1
        queue.task_done()

async def logger(counter, total_to_check, start_offset):
    start_time = time.time()
    total_target = total_to_check + start_offset
    print(f"\n{'='*50}\n📡 ПРОВЕРКА ЗАПУЩЕНА | Потоков: {MAX_WORKERS}\n{'='*50}")

    while True:
        await asyncio.sleep(REPORT_INTERVAL)
        checked_now = counter['checked']
        if checked_now == 0 and start_offset == 0:
            print("⏳ Подготовка воркеров...")
            continue
            
        elapsed = time.time() - start_time
        speed = checked_now / elapsed if elapsed > 0 else 0
        current_total = checked_now + start_offset
        percent = (current_total / total_target * 100) if total_target > 0 else 0
        
        rem_ips = total_to_check - checked_now
        rem_min = int(rem_ips / speed / 60) if speed > 0 else 0
        
        print(f"📊 [ {percent:6.2f}% ] | IP: {current_total}/{total_target} | Elite: {counter['found']} | {speed:.1f} IP/сек | ~{rem_min} мин. ост.")

async def main():
    if not os.path.exists(INPUT_FILE):
        print(f"❌ Файл {INPUT_FILE} не найден.")
        return

    # 1. Читаем цепочку уже найденных IP для синхронизации
    elite_chain = []
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r") as f:
            for line in f:
                parts = line.strip().split(':')
                if parts:
                    ip = parts[0]
                    if not elite_chain or elite_chain[-1] != ip:
                        elite_chain.append(ip)

    # Определяем цель для синхронизации (предпоследний IP)
    target_ip = None
    if len(elite_chain) >= 2:
        target_ip = elite_chain[-2]
    elif len(elite_chain) == 1:
        target_ip = elite_chain[0]

    # 2. Анализ файла
    print("📏 Анализ исходного файла...")
    with open(INPUT_FILE, "rb") as f:
        total_lines = sum(1 for _ in f)

    processed_before = 0
    queue = asyncio.Queue(maxsize=150)
    counter = {'checked': 0, 'found': len(elite_chain)}

    # 3. Синхронизация и чтение
    connector = aiohttp.TCPConnector(limit=MAX_WORKERS, ssl=False, force_close=True)
    async with aiohttp.ClientSession(connector=connector) as session:
        # Запуск воркеров
        workers = [asyncio.create_task(worker(queue, session, counter)) for _ in range(MAX_WORKERS)]

        with open(INPUT_FILE, "r") as f:
            # Если есть за что зацепиться — мотаем цепочку
            if target_ip:
                print(f"🔍 Синхронизация до IP: {target_ip}...")
                current_idx = 0
                for line in f:
                    processed_before += 1
                    ip_in_file = line.split(':')[0].strip()
                    
                    if ip_in_file == elite_chain[current_idx]:
                        if ip_in_file == target_ip:
                            print(f"✅ Точка найдена на строке {processed_before}. Возобновляем.")
                            break
                        if current_idx < len(elite_chain) - 1:
                            current_idx += 1
                    
                    if processed_before % 100000 == 0:
                        print(f"  ...пройдено {processed_before} строк")
            else:
                print("🚀 Начинаем проверку с чистого листа.")

            total_to_check = total_lines - processed_before
            log_task = asyncio.create_task(logger(counter, total_to_check, processed_before))

            # Основной цикл подачи данных
            current_ip, current_ports = None, []
            for line in f:
                parts = line.strip().split(':')
                if len(parts) < 2: continue
                ip, port = parts[0], parts[1]

                if ip != current_ip:
                    if current_ip:
                        await queue.put((current_ip, current_ports))
                    current_ip, current_ports = ip, [port]
                else:
                    current_ports.append(port)

            if current_ip:
                await queue.put((current_ip, current_ports))

            # Завершение
            await queue.join()
            for _ in range(MAX_WORKERS):
                await queue.put(None)
            await asyncio.gather(*workers)
            log_task.cancel()

    # 4. Финальная проверка целостности
    final_total = processed_before + counter['checked']
    print(f"\n{'='*50}\n🏁 ПРОВЕРКА ЗАВЕРШЕНА")
    print(f"📈 Всего в файле: {total_lines} строк")
    print(f"📉 Обработано: {final_total} строк")
    
    if final_total >= total_lines - 1:
        print("✅ Данные проверены полностью.")
    else:
        print(f"⚠️ Пропущено: {total_lines - final_total} строк. Проверьте логи.")

    # 5. Обогащение портов (Финальная сборка)
    print(f"\n📦 ОБОГАЩЕНИЕ ELITE IP (сбор всех портов)...")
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
    print("✨ Файл элитных прокси обогащен всеми портами из базы.")
    print(f"{'='*50}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Прервано пользователем. Прогресс сохранен.")
