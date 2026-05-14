#!/bin/bash

TARGET_DIR="./proxies"
mkdir -p "$TARGET_DIR"

FIXED_PREFIX="proxy_list"
TIMESTAMP=$(date +"%Y%m%d_%H%M")

# Список URL
RAW_SOURCES=(
    "https://raw.githubusercontent.com/wiki/gfpcom/free-proxy-list/lists/http.txt"
    "https://raw.githubusercontent.com/wiki/gfpcom/free-proxy-list/lists/https.txt"
    "https://raw.githubusercontent.com/wiki/gfpcom/free-proxy-list/lists/socks4.txt"
    "https://raw.githubusercontent.com/wiki/gfpcom/free-proxy-list/lists/socks5.txt"
    "https://raw.githubusercontent.com/nguywnben/daily-proxy-updates/main/proxies/all.txt"
    "https://raw.githubusercontent.com/nestorchurin/proxy-list/main/proxies/clean/http.txt"
    "https://raw.githubusercontent.com/nestorchurin/proxy-list/main/proxies/clean/socks4.txt"
    "https://raw.githubusercontent.com/nestorchurin/proxy-list/main/proxies/clean/socks5.txt"
    "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/all/data.json"
    "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/all/data.txt"
    "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/http/data.txt"
    "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/https/data.txt"
    "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/socks4/data.txt"
    "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/countries/US/data.txt"
    "https://cdn.jsdelivr.net/gh/officialputuid/ProxyForEveryone@main/xResults/Proxies.txt"
    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=2000&country=all&ssl=all&anonymity=all"
    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks4&timeout=3000&country=all"
    "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/http.txt"
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt"
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"
    "https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt"
    "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt"
    "https://raw.githubusercontent.com/mmpx12/proxy-list/master/tor-exit-nodes.txt"
    "https://raw.githubusercontent.com/mmpx12/proxy-list/master/proxies.txt"
    "https://proxylist.geonode.com/api/proxy-list?protocols=socks5%2Chttp&limit=500&page=1&sort_by=lastChecked&sort_type=desc"
    "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&proxy_format=protocolipport&format=text"
    "https://raw.githubusercontent.com/Ian-Lusule/Proxies/main/proxies/http.txt"
    "https://raw.githubusercontent.com/Ian-Lusule/Proxies/main/proxies/socks4.txt"
    "https://raw.githubusercontent.com/Ian-Lusule/Proxies/main/proxies/socks5.txt"
    "https://raw.githubusercontent.com/VPSLabCloud/VPSLab-Free-Proxy-List/main/all_elite.txt"
    "https://raw.githubusercontent.com/VPSLabCloud/VPSLab-Free-Proxy-List/main/all_ssl.txt"
    "https://raw.githubusercontent.com/VPSLabCloud/VPSLab-Free-Proxy-List/main/all_anonymous.txt"
    "https://raw.githubusercontent.com/VPSLabCloud/VPSLab-Free-Proxy-List/main/socks4_all.txt"
    "https://raw.githubusercontent.com/shubhamshendre/Free-Proxies/main/http.txt"
    "https://raw.githubusercontent.com/shubhamshendre/Free-Proxies/main/socks4.txt"
    "https://raw.githubusercontent.com/shubhamshendre/Free-Proxies/main/socks5.txt"
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/all_ssl_elite.txt"
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/all_anonymous.txt"
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4_all.txt"
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/all_ssl.txt"
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http_anonymous.txt"
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http_ssl_elite.txt"
    "https://proxies.giftedtech.co.ke/files/http.json"
    "https://proxies.giftedtech.co.ke/files/socks4.json"
    "https://proxies.giftedtech.co.ke/files/socks5.json"
    "https://raw.githubusercontent.com/proxygenerator1/ProxyGenerator/main/Stable/ALL.txt"
    "https://raw.githubusercontent.com/sakha1370/OpenRay/main/output/all_valid_proxies.txt"
    "https://raw.githubusercontent.com/linzjian666/chromego_extractor/main/outputs/proxy_urls.txt"
    "https://raw.githubusercontent.com/zloi-user/hideip.me/main/connect.txt"
    "https://raw.githubusercontent.com/zloi-user/hideip.me/main/http.txt"
    "https://raw.githubusercontent.com/zloi-user/hideip.me/main/https.txt"
    "https://raw.githubusercontent.com/zloi-user/hideip.me/main/socks4.txt"
    "https://raw.githubusercontent.com/zloi-user/hideip.me/main/socks5.txt"
)

# Удаляем дубликаты ссылок перед запуском
SOURCES=($(printf "%s\n" "${RAW_SOURCES[@]}" | sort -u))

echo "--- Запуск скачивания: $TIMESTAMP ---"
python read_proxy_dynamic.py 
echo "Уникальных источников: ${#SOURCES[@]}"

INDEX=1
for URL in "${SOURCES[@]}"; do
    FILENAME="${FIXED_PREFIX}_${TIMESTAMP}_${INDEX}.txt"
    echo "[$INDEX/${#SOURCES[@]}] Загрузка: $URL"
    
    # Скачиваем с таймаутом, чтобы скрипт не завис на битой ссылке
    curl -s -L --connect-timeout 10 -o "$TARGET_DIR/$FILENAME" "$URL"
    
    # Добавляем пустую строку
    sed -i '$a\' "$TARGET_DIR/$FILENAME"
    
    ((INDEX++))
done

echo "--- Сбор завершен. Все файлы в $TARGET_DIR ---"
echo "Все файлы ( $((INDEX-1)) шт. ) успешно скачаны в $TARGET_DIR"

# --- БЛОК ОЧИСТКИ (Удаление старых файлов) ---
# Оставляем только файлы, созданные за последние 24 часа (1440 минут)
# Все, что старше — удаляем, чтобы диск не переполнился
#find "$TARGET_DIR" -name "proxy_*" -mmin +1440 -delete
# 2. Проверяем, не пустой ли получился файл (защита от сбоя)
if [ -s proxies_elite.txt ]; then
    # Делаем резервную копию предыдущего состояния (на всякий случай)
    cp proxies_elite.txt proxies_elite.bak
    
    echo "✅ Старая База Elite успешно сохранена. "
else
    echo "❌ Ошибка: Результирующий файл пуст. Операция отменена."
fi

python make_proxy_modify_2.py
echo "--- Файлы обьеденены - завершена ---"
python checker_modify_3.py
echo "--- Предварительная проверка завершена ---"
python make_blacklist.py
echo "--- Очистка завершена ---"
python checker_elite.py
echo "--- формироавание завершено ---"
