#!/bin/bash

# --- 1. ПРОВЕРКА ОКРУЖЕНИЯ (Для Debian Lite) ---
if ! command -v git &> /dev/null; then
    echo "📦 Git не найден. Устанавливаю..."
    sudo apt update && sudo apt install git -y
fi

# Настройки Git
git config --global user.email "isra.gogreen@gmail.com"
git config --global user.name "isragogreen"

# --- 2. ПРОВЕРКА SSH КЛЮЧЕЙ ---
SSH_KEY="$HOME/.ssh/id_rsa"
if [ ! -f "$SSH_KEY" ]; then
    echo "🔑 Генерирую SSH ключ (RSA 4096)..."
    mkdir -p "$HOME/.ssh"
    ssh-keygen -t rsa -b 4096 -C "isra.gogreen@gmail.com" -N "" -f "$SSH_KEY"
    echo "-------------------------------------------------------"
    echo "СКОПИРУЙ ЭТОТ КЛЮЧ И ДОБАВЬ НА GITHUB (Settings -> SSH keys):"
    cat "${SSH_KEY}.pub"
    echo "-------------------------------------------------------"
    exit 1 # Останавливаем, чтобы пользователь добавил ключ
fi

# --- 3. ПОДГОТОВКА ДИРЕКТОРИЙ ---
TARGET_DIR="./proxies"
mkdir -p "$TARGET_DIR"
TIMESTAMP=$(date +"%Y%m%d_%H%M")

# --- 4. ЛОГИКА СБОРА И ПРОВЕРКИ ---
# (Твой существующий блок скачивания curl и запуска python)
# ... [здесь твой блок скачивания и python read_proxy_dynamic.py] ...

python make_proxy_modify_2.py
python checker_modify_3.py
python make_blacklist.py
python checker_elite.py

echo "--- Формирование завершено. Подготовка к Git ---"

# --- 5. БЛОК GIT (С ПРОВЕРКОЙ СОЕДИНЕНИЯ) ---
# Проверяем SSH соединение с GitHub (очень важно для Zero, чтобы не зависнуть)
ssh -o ConnectTimeout=5 -o BatchMode=yes -T git@github.com 2>&1 | grep -q "Hi isragogreen"

if [ $? -eq 0 ]; then
    echo "✅ Авторизация успешна. Начинаем Push..."
    
    # Инициализация репозитория, если это первый запуск в папке
    if [ ! -d ".git" ]; then
        git init
        # ЗАМЕНИ 'your-repo-name' на реальное имя твоего репозитория!
        git remote add origin git@github.com:isragogreen/your-repo-name.git
        git branch -M main
    fi

    git add proxy_db.jsonl proxies_elite.txt
    
    COMMIT_MSG="Update proxies: $(date +'%Y-%m-%d %H:%M') [Pi Zero]"
    
    # Проверяем, есть ли что коммитить
    if ! git diff-index --quiet HEAD --; then
        git commit -m "$COMMIT_MSG"
        git push origin main
        echo "🚀 База успешно отправлена на GitHub."
    else
        echo "😴 Изменений в базе нет, пропускаем push."
    fi
else
    echo "❌ Ошибка SSH: GitHub отклонил ключ или нет интернета."
fi
