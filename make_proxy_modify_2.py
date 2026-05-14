#!/usr/bin/env python3
import re
import os
import pandas as pd
import numpy as np
import sys
import time

def extract_from_file(filename: str):
    """Извлекает IP:port и возвращает список уникальных строк."""
    if not os.path.exists(filename):
        return []
    
    try:
        with open(filename, 'rb') as f:
            raw = f.read()
        text = raw.decode('utf-8', errors='replace')
    except Exception as e:
        return []

    found = []
    # 1. Поиск IP:PORT
    direct_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d{2,5})\b'
    direct_matches = re.findall(direct_pattern, text)
    for ip, port in direct_matches:
        if all(0 <= int(x) <= 255 for x in ip.split('.')):
            found.append(f"{ip}:{port}")

    # 2. Поиск в JSON
    ips = list(re.finditer(r'"ip"\s*[:=]\s*"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"', text))
    ports = list(re.finditer(r'"port"\s*[:=]\s*"(\d+)"', text))
    if ips and ports:
        for ip_m in ips:
            ip_val, ip_pos = ip_m.group(1), ip_m.start()
            for port_m in ports:
                port_val, port_pos = port_m.group(1), port_m.start()
                if abs(ip_pos - port_pos) < 150:
                    if all(0 <= int(x) <= 255 for x in ip_val.split('.')):
                        found.append(f"{ip_val}:{port_val}")
                    break 
    return found

def main():
    target_dir = "proxies"
    blacklist_file = "proxies_blacklist.parquet"
    output_file = "proxies_free.txt"
    
    if not os.path.exists(target_dir):
        print(f"❌ Ошибка: Директория '{target_dir}' не найдена.")
        return

    all_files = []
    for root, _, files in os.walk(target_dir):
        for f in files:
            if f.lower().endswith(".txt"):
                all_files.append(os.path.join(root, f))

    total_files = len(all_files)
    if total_files == 0:
        print("❌ В папке нет .txt файлов.")
        return

    all_proxies_list = []
    start_time = time.time()

    print(f"🚀 Начинаю сбор данных из {total_files} файлов...")
    
    # 1. Сбор данных с прогресс-баром
    for i, file_path in enumerate(all_files, 1):
        found = extract_from_file(file_path)
        all_proxies_list.extend(found)
        
        # Прогресс в консоли
        percent = (i / total_files) * 100
        sys.stdout.write(f"\r[{percent:3.1f}%] Файл {i}/{total_files} | Найдено: {len(all_proxies_list):,}")
        sys.stdout.flush()

    if not all_proxies_list:
        print("\n❌ Прокси не найдены.")
        return

    print(f"\n\n📊 Этап постобработки...")
    
    # 2. Векторная очистка дубликатов
    df = pd.DataFrame({'proxy': all_proxies_list})
    raw_total = len(df)
    df = df.drop_duplicates(subset=['proxy'])
    internal_duplicates = raw_total - len(df)
    print(f"✅ Дубликаты внутри файлов удалены: -{internal_duplicates:,}")

    # 3. Векторное вычитание Blacklist
    blacklisted_count = 0
    if os.path.exists(blacklist_file):
        print(f"🧱 Фильтрация по Blacklist ({blacklist_file})...")
        df_bl = pd.read_parquet(blacklist_file)
        
        # Оптимизация через set для мгновенного isin
        bl_ips_set = set(df_bl['ip'].astype(str).values)
        
        # Извлекаем IP для сравнения
        df['ip'] = df['proxy'].str.split(':').str[0]
        
        mask_is_black = df['ip'].isin(bl_ips_set)
        blacklisted_count = mask_is_black.sum()
        
        # Вычитание
        df = df[~mask_is_black]
    else:
        print("⚠️ Blacklist отсутствует. Пропускаю вычитание.")

    # 4. Сохранение
    final_list = sorted(df['proxy'].tolist())
    with open(output_file, "w") as f:
        f.write("\n".join(final_list))

    # --- ПОДРОБНЫЙ ОТЧЕТ ---
    end_time = time.time()
    duration = end_time - start_time

    print("\n" + "═"*60)
    print(f"🏆 ИТОГОВЫЙ ОТЧЕТ ПО СБОРУ")
    print("═"*60)
    print(f"⏱ Время выполнения:        {duration:.2f} сек.")
    print(f"📂 Обработано файлов:       {total_files:,}")
    print(f"📥 Всего строк извлечено:   {raw_total:,}")
    print(f"♻️ Удалено дубликатов:      {internal_duplicates:,}")
    print(f"🚫 Отсеяно по Blacklist:    {blacklisted_count:,}")
    print(f"✨ Итого в {output_file}:    {len(final_list):,}")
    print("═"*60)
    
    if not df.empty:
        print("\nПревью (первые 3):")
        for p in final_list[:3]:
            print(f"  • {p}")
    print()

if __name__ == "__main__":
    main()
