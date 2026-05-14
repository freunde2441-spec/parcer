import random
import time
import subprocess
import logging
import re
import os
from tqdm import tqdm
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# Настройка логирования
os.makedirs('./proxies', exist_ok=True)
logging.basicConfig(
    filename='./proxies/scraper_dinamic.log', 
    level=logging.INFO, 
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)

def get_browser(p):
    """
    Пытается запустить Chromium с флагами оптимизации для Raspberry Pi.
    В случае неудачи (например, SIGILL) переключается на Firefox.
    """
    # 1. Попытка запуска Chromium
    chromium_path = '/usr/bin/chromium'
    try:
        logger.info("Попытка запуска Chromium...")
        browser = p.chromium.launch(
            executable_path=chromium_path,
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--password-store=basic",           # Решает проблему с OSCrypt из логов
                "--disable-features=SegmentationPlatform", # Отключает тяжелую аналитику
                "--no-first-run"
            ]
        )
        logger.info("Успешно: Работаем через Chromium")
        return browser, "chromium"
    except Exception as e:
        logger.warning(f"Chromium не запустился (ошибка процессора или библиотек): {str(e)[:50]}")

    # 2. Попытка запуска Firefox (Mozilla)
    firefox_path = '/usr/bin/firefox'
    try:
        logger.info("Попытка запуска Firefox...")
        browser = p.firefox.launch(
            executable_path=firefox_path,
            headless=True
        )
        logger.info("Успешно: Работаем через Firefox")
        return browser, "firefox"
    except Exception as e:
        logger.error(f"Критическая ошибка: Ни один браузер не запустился. {e}")
        raise e

def scrape_all_pages(limit=85):
    stats = {"pages_scanned": 0, "proxies_found": 0, "errors": 0}
    output_file = "./proxies/proxies_clean.txt"
    
    with sync_playwright() as p:
        try:
            browser, b_type = get_browser(p)
            
            # Адаптивный User-Agent
            if b_type == "chromium":
                ua = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            else:
                ua = "Mozilla/5.0 (X11; Linux aarch64; rv:109.0) Gecko/20100101 Firefox/115.0"

            context = browser.new_context(user_agent=ua)
            page = context.new_page()

            with open(output_file, "a") as f:
                pbar = tqdm(total=limit, desc="Parsing Pages")
                
                for page_num in range(1, limit + 1):
                    try:
                        # Замените URL на ваш целевой
                        page.goto("ВАШ_URL_ЗДЕСЬ", timeout=60000)
                        
                        # Ждем загрузки данных (подстройте селектор под свой сайт)
                        page.wait_for_selector('table', timeout=10000)
                        
                        # Логика извлечения (пример)
                        content = page.content()
                        # Тут ваш regex или парсинг строк...
                        
                        stats["pages_scanned"] += 1
                        pbar.update(1)
                        time.sleep(random.uniform(2, 5)) # Пауза для Raspberry Pi
                        
                    except Exception as e:
                        logger.error(f"Ошибка на странице {page_num}: {str(e)[:100]}")
                        stats["errors"] += 1
                        continue
                
                pbar.close()
        finally:
            if 'browser' in locals():
                browser.close()
            logger.info(f"Итог: Найдено {stats['proxies_found']}, ошибок {stats['errors']}")

if __name__ == "__main__":
    scrape_all_pages(limit=85)
