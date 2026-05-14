#!/usr/bin/env python3
import re
import os

def extract_from_file(filename: str) -> list:
    """Извлекает IP:port и выводит статистику по файлу"""
    print(f"\n{'='*60}\n📄 ФАЙЛ: {filename}\n{'='*60}")
    
    if not os.path.exists(filename):
        print("❌ Ошибка: Файл не найден")
        return []
    
    try:
        with open(filename, 'rb') as f:
            raw = f.read()
        text = raw.decode('utf-8', errors='replace')
    except Exception as e:
        print(f"❌ Ошибка чтения: {e}")
        return []

    found_in_file = []
    
    # 1. УНИВЕРСАЛЬНЫЙ ПОИСК (Заменяет direct_pattern)
    # Ищет IP:PORT, IP PORT, IP\tPORT
    # Группа 1: IP, Группа 2: Порт
    univ_pattern = r'(\d{1,3}(?:\.\d{1,3}){3})(?:[:\s]+)(\d{2,5})\b'
    univ_matches = re.findall(univ_pattern, text)
    
    for ip, port in univ_matches:
        try:
            if all(0 <= int(x) <= 255 for x in ip.split('.')):
                if 1 <= int(port) <= 65535: # Доп. проверка диапазона порта
                    found_in_file.append(f"{ip}:{port}")
        except ValueError:
            continue

    # 2. Поиск в JSON структурах
    ips = list(re.finditer(r'"ip"\s*[:=]\s*"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"', text))
    ports = list(re.finditer(r'"port"\s*[:=]\s*"(\d+)"', text))
    
    json_count = 0
    if ips and ports:
        for ip_m in ips:
            ip_val, ip_pos = ip_m.group(1), ip_m.start()
            for port_m in ports:
                port_val, port_pos = port_m.group(1), port_m.start()
                if abs(ip_pos - port_pos) < 150:
                    if all(0 <= int(x) <= 255 for x in ip_val.split('.')):
                        found_in_file.append(f"{ip_val}:{port_val}")
                        json_count += 1
                    break 

    total_raw = len(found_in_file)
    unique_in_file = list(dict.fromkeys(found_in_file))
    duplicates = total_raw - len(unique_in_file)

    print(f"🔍 Найдено всего: {total_raw}")
    print(f"   - Через Текст (универсально): {len(univ_matches)}")
    print(f"   - Через JSON:                {json_count}")
    print(f"✨ Уникальных в файле: {len(unique_in_file)}")
    print(f"♻️  Дубликатов в файле: {duplicates}")
    
    return unique_in_file

def main():
    target_dir = "proxies"
    all_proxies_list = []
    
    if not os.path.exists(target_dir):
        print(f"❌ Директория '{target_dir}' не обнаружена.")
        return

    # Рекурсивный обход
    files_processed = 0
    for root, dirs, files in os.walk(target_dir):
        for file in files:
            if file.lower().endswith(".txt"):
                file_path = os.path.join(root, file)
                all_proxies_list.extend(extract_from_file(file_path))
                files_processed += 1
    
    if all_proxies_list:
        # Финальная очистка
        total_collected = len(all_proxies_list)
        final_list = sorted(list(set(all_proxies_list)))
        total_unique = len(final_list)
        total_duplicates = total_collected - total_unique
        
        output_file = "proxies_free.txt"
        with open(output_file, "w") as f:
            f.write("\n".join(final_list))
        
        print(f"\n\n" + "#"*60)
        print(f"🏆 ИТОГОВЫЙ ОТЧЕТ")
        print(f"#"*60)
        print(f"📂 Обработано файлов:   {files_processed}")
        print(f"📥 Всего записей:       {total_collected}")
        print(f"🧹 Общих дубликатов:    {total_duplicates}")
        print(f"✅ Чистых уникальных:   {total_unique}")
        print(f"💾 Результат сохранен:  {output_file}")
        print(f"#"*60 + "\n")
        
        if final_list:
            print("Превью (первые 5):")
            for p in final_list[:5]:
                print(f"  {p}")
    else:
        print("\n❌ В указанных файлах прокси не обнаружены.")

if __name__ == "__main__":
    main()
