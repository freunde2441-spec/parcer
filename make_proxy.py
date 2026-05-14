#!/usr/bin/env python3
"""
Парсит IP:port из ЛЮБОГО файла, удаляет дубликаты
"""

import re
import os


def extract_from_file(filename: str) -> list:
    """Извлекает все IP:port из файла любого формата"""
    print(f"\n{'='*50}")
    print(f"Файл: {filename}")
    print(f"{'='*50}")
    
    if not os.path.exists(filename):
        print(f"❌ Не найден")
        return []
    
    with open(filename, 'rb') as f:
        raw = f.read()
    
    print(f"Размер: {len(raw)} bytes")
    text = raw.decode('utf-8', errors='replace')
    text = ''.join(c if ord(c) >= 32 or c in '\n\r\t' else ' ' for c in text)
    
    proxies = []
    
    # Паттерн 1: "ip":"1.2.3.4" + "port":"8080"
    ip_pattern = r'"ip"\s*[:=]\s*"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"'
    port_pattern = r'"port"\s*[:=]\s*"(\d+)"'
    
    ips = list(re.finditer(ip_pattern, text))
    ports = list(re.finditer(port_pattern, text))
    
    print(f"Найдено IP-полей: {len(ips)}")
    print(f"Найдено port-полей: {len(ports)}")
    
    used_ports = set()
    for ip_match in ips:
        ip_pos = ip_match.start()
        ip = ip_match.group(1)
        
        best_port = None
        best_dist = 300
        
        for port_match in ports:
            if port_match in used_ports:
                continue
            port_pos = port_match.start()
            dist = abs(port_pos - ip_pos)
            if dist < best_dist:
                best_dist = dist
                best_port = port_match
        
        if best_port:
            port = best_port.group(1)
            used_ports.add(best_port)
            proxies.append((ip, port))
    
    # Паттерн 2: Таблица
    if len(proxies) < 10:
        print("Пробуем табличный парсинг...")
        for line in text.split('\n'):
            match = re.match(r'^(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})[\t\s:]+(\d{2,5})\b', line.strip())
            if match:
                ip, port = match.groups()
                octets = [int(x) for x in ip.split('.')]
                if all(0 <= o <= 255 for o in octets):
                    proxies.append((ip, port))
    
    # Паттерн 3: Просто IP:PORT
    if len(proxies) < 10:
        print("Пробуем простой список IP:PORT...")
        for line in text.split('\n'):
            match = re.match(r'^(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})[:\s]+(\d{2,5})$', line.strip())
            if match:
                ip, port = match.groups()
                octets = [int(x) for x in ip.split('.')]
                if all(0 <= o <= 255 for o in octets):
                    proxies.append((ip, port))
    
    # Уникальные внутри файла (по IP:port)
    seen = set()
    unique = []
    for ip, port in proxies:
        key = f"{ip}:{port}"
        if key not in seen:
            seen.add(key)
            unique.append(f"http://{ip}:{port}")
    
    print(f"✓ Уникальных в файле: {len(unique)}")
    return unique


def main():
    files = ["proxy1.txt", "proxy2.txt", "proxy_geonode.txt", 
             "proxy_scrape.txt", "proxy_github.txt",   "proxy_socks5.txt"
             ,   "proxy3.txt",   "proxy_list.txt"]
    all_proxies = []
    
    for fname in files:
        if os.path.exists(fname):
            proxies = extract_from_file(fname)
            all_proxies.extend(proxies)
    
    if all_proxies:
        # === ФИНАЛЬНАЯ ДЕДУПЛИКАЦИЯ ПО ВСЕМ ФАЙЛАМ ===
        # Нормализуем: убираем http:// для сравнения
        normalized = {}
        for p in all_proxies:
            # Ключ: IP:PORT без http://
            key = p.replace("http://", "")
            # Сохраняем первый встреченный формат
            if key not in normalized:
                normalized[key] = p
        
        unique = list(normalized.values())
        
        # Сохраняем
        with open("proxies_free.txt", "w") as f:
            f.write("\n".join(unique))
        
        print(f"\n{'='*50}")
        print(f"✅ ИТОГО: {len(unique)} уникальных прокси")
        print(f"   Удалено дубликатов: {len(all_proxies) - len(unique)}")
        print(f"{'='*50}")
        print("Первые 10:")
        for p in unique[:10]:
            print(f"  {p}")
    else:
        print("\n❌ Ничего не найдено")


if __name__ == "__main__":
    main()
