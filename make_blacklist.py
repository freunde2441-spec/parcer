import pandas as pd
import numpy as np
import os
import time
import sys

def run_vector_pipeline():
    f_free = 'proxies_free.txt'
    f_elite = 'proxies_elite.txt'
    p_blacklist = 'proxies_blacklist.parquet'

    # Проверка файлов
    if not os.path.exists(f_free) or not os.path.exists(f_elite):
        print("Ошибка: Входные файлы не найдены!"); return

    print(f"[{time.strftime('%H:%M:%S')}] Загрузка векторов в память...")

    # Читаем данные как объекты Series (векторы)
    s_free = pd.read_csv(f_free, names=['proxy'], header=None, dtype=str)['proxy'].str.strip().dropna()
    s_elite = pd.read_csv(f_elite, names=['proxy'], header=None, dtype=str)['proxy'].str.strip().dropna()

    # Извлекаем IP-векторы для сопоставления
    ip_free = s_free.str.split(':').str[0]
    ip_elite = s_elite.str.split(':').str[0]

    # --- ШАГ 1: ОБОГАЩЕНИЕ ELITE (Elite = Elite + Free_where_IP_in_Elite) ---
    # Векторная маска: какие IP из Free уже есть в Elite
    mask_is_elite_ip = ip_free.isin(ip_elite.unique())
    
    # Те прокси, которые дополняют список Elite (новые порты для старых IP)
    df_enriched = s_free[mask_is_elite_ip]
    
    # Объединяем векторы и удаляем дубликаты
    s_elite_final = pd.concat([s_elite, df_enriched]).drop_duplicates()
    s_elite_final.to_csv(f_elite, index=False, header=False)
    
    enriched_count = len(s_elite_final) - len(s_elite)

    # --- ШАГ 2: ВЫЧИТАНИЕ (Free = Free - Elite_final) ---
    # Убираем из Free всё, что теперь стало Elite (включая обогащенные порты)
    s_free_remaining = s_free[~s_free.isin(s_elite_final)]

    # --- ШАГ 3: ОБНОВЛЕНИЕ BLACKLIST (Blacklist = Blacklist + Remaining_Free_IPs) ---
    # Нам нужны только уникальные IP из остатков Free
    ip_remaining_unique = s_free_remaining.str.split(':').str[0].unique()
    
    if os.path.exists(p_blacklist):
        df_bl = pd.read_parquet(p_blacklist)
    else:
        df_bl = pd.DataFrame(columns=['ip'])

    # Векторное сложение с удалением дубликатов
    df_new_bad = pd.DataFrame({'ip': ip_remaining_unique})
    df_bl_final = pd.concat([df_bl, df_new_bad]).drop_duplicates(subset=['ip'])
    
    # Сохраняем в Parquet (эффективное хранение строк с компрессией)
    df_bl_final.to_parquet(p_blacklist, engine='pyarrow', compression='snappy', index=False)

    # --- ШАГ 4: СТАТИСТИКА ---
    stats = {
        'total_free': len(s_free),
        'enriched': enriched_count,
        'new_blacklist': len(df_bl_final) - len(df_bl),
        'total_blacklist': len(df_bl_final)
    }

    # Архивируем Free
    os.rename(f_free, f"{f_free}_{int(time.time())}.old")

    print("\n" + "="*50)
    print(f" ВЕКТОРНЫЙ ОТЧЕТ")
    print("-" * 50)
    print(f" Исходный Free вектор:    {stats['total_free']:,}")
    print(f" Обогащено Elite портов:   {stats['enriched']:,}")
    print(f" Новых IP в Blacklist:     {stats['new_blacklist']:,}")
    print(f" Всего в Blacklist базе:   {stats['total_blacklist']:,}")
    print("="*50)

if __name__ == "__main__":
    run_vector_pipeline()
