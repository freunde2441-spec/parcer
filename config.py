"""
Центральная конфигурация для обоих скраперов
"""

from typing import List, Dict, Tuple

# ==================== ГЕОГРАФИЯ ====================

REGIONS: List[str] = [
    "us",  # USA
    "gb",  # UK
    "de",  # Germany
    "fr",  # France
    "jp",  # Japan
    "ca",  # Canada
    "au",  # Australia
    "br",  # Brazil
    "in",  # India
    "ru",  # Russia
    "it",  # Italy
    "es",  # Spain
    "nl",  # Netherlands
    "se",  # Sweden
    "mx",  # Mexico
    "kr",  # South Korea
    "tr",  # Turkey
    "id",  # Indonesia
]

# ==================== КАТЕГОРИИ ====================

CATEGORIES: List[str] = [
    # Игры
    "GAME_ACTION",
    "GAME_ADVENTURE", 
    "GAME_ARCADE",
    "GAME_BOARD",
    "GAME_CARD",
    "GAME_CASINO",
    "GAME_CASUAL",
    "GAME_EDUCATIONAL",
    "GAME_MUSIC",
    "GAME_PUZZLE",
    "GAME_RACING",
    "GAME_ROLE_PLAYING",
    "GAME_SIMULATION",
    "GAME_SPORTS",
    "GAME_STRATEGY",
    "GAME_TRIVIA",
    "GAME_WORD",
    
    # Бизнес и финансы
    "FINANCE",
    "BUSINESS",
    "PRODUCTIVITY",
    
    # Лайфстайл
    "DATING",
    "SOCIAL",
    "COMMUNICATION",
    "LIFESTYLE",
    
    # Здоровье
    "HEALTH_FITNESS",
    "MEDICAL",
    
    # Развлечения
    "ENTERTAINMENT",
    "PHOTOGRAPHY",
    "VIDEO_PLAYERS",
    
    # Образование и путешествия
    "EDUCATION",
    "TRAVEL",
    "MAPS_NAVIGATION",
    
    # Шопинг и еда
    "SHOPPING",
    "FOOD_DRINK",
    
    # Утилиты
    "TOOLS",
    "PERSONALIZATION",
    "WEATHER",
]

# ==================== ПОИСКОВЫЕ ЗАПРОСЫ ПО КАТЕГОРИЯМ ====================

CATEGORY_QUERIES: Dict[str, List[str]] = {
    # Игры
    "GAME_ACTION": ["shooter", "battle royale", "fighting", "action rpg", "platformer"],
    "GAME_ADVENTURE": ["adventure game", "open world", "survival", "exploration"],
    "GAME_ARCADE": ["arcade", "retro", "classic arcade", "endless runner"],
    "GAME_BOARD": ["chess", "checkers", "board game", "monopoly"],
    "GAME_CARD": ["poker", "solitaire", "card game", "blackjack"],
    "GAME_CASINO": ["slots", "casino", "roulette", "bingo"],
    "GAME_CASUAL": ["match 3", "puzzle", "casual game", "time management"],
    "GAME_EDUCATIONAL": ["math game", "learning", "educational", "kids game"],
    "GAME_MUSIC": ["rhythm game", "music", "guitar hero", "piano tiles"],
    "GAME_PUZZLE": ["puzzle", "brain teaser", "logic", "crossword"],
    "GAME_RACING": ["racing", "car game", "motorbike", "drift"],
    "GAME_ROLE_PLAYING": ["rpg", "mmorpg", "gacha", "turn based rpg"],
    "GAME_SIMULATION": ["simulator", "tycoon", "life sim", "city building"],
    "GAME_SPORTS": ["football", "basketball", "soccer", "golf"],
    "GAME_STRATEGY": ["strategy", "rts", "tower defense", "4x"],
    "GAME_TRIVIA": ["quiz", "trivia", "word game", "spelling"],
    "GAME_WORD": ["scrabble", "word search", "crossword", "anagram"],
    
    # Бизнес
    "FINANCE": ["budget", "investing", "crypto", "banking", "expense tracker"],
    "BUSINESS": ["invoice", "crm", "project management", "scanner"],
    "PRODUCTIVITY": ["habit tracker", "pomodoro", "todo", "calendar"],
    
    # Социальное
    "DATING": ["dating", "match", "meet people", "relationship", "hookup"],
    "SOCIAL": ["social network", "community", "forum", "messenger"],
    "COMMUNICATION": ["messenger", "video call", "chat", "email"],
    "LIFESTYLE": ["fashion", "home design", "diy", "beauty"],
    
    # Здоровье
    "HEALTH_FITNESS": ["workout", "calorie counter", "yoga", "meditation", "running"],
    "MEDICAL": ["symptom checker", "medical reference", "medication", "doctor"],
    
    # Развлечения
    "ENTERTAINMENT": ["streaming", "movies", "tv", "live events"],
    "PHOTOGRAPHY": ["photo editor", "camera", "collage", "filter"],
    "VIDEO_PLAYERS": ["video player", "media player", "subtitle", "converter"],
    
    # Образование и путешествия
    "EDUCATION": ["language learning", "course", "tutor", "homework"],
    "TRAVEL": ["booking", "flight", "hotel", "travel guide", "itinerary"],
    "MAPS_NAVIGATION": ["gps", "offline maps", "navigation", "traffic"],
    
    # Шопинг и еда
    "SHOPPING": ["coupon", "cashback", "price compare", "wishlist"],
    "FOOD_DRINK": ["recipe", "food delivery", "restaurant", "cooking"],
    
    # Утилиты
    "TOOLS": ["file manager", "cleaner", "calculator", "compass"],
    "PERSONALIZATION": ["launcher", "wallpaper", "widget", "theme"],
    "WEATHER": ["weather forecast", "radar", "storm alert"],
}

# ==================== ПАРАМЕТРЫ ФИЛЬТРАЦИИ ====================

MAX_RATING: float = 3.5          # Максимальный рейтинг (включительно)
MIN_REVENUE: float = 50000       # Минимальная выручка ($)
MAX_REVENUE: float = 100000      # Максимальная выручка ($)

# ==================== ПАРАМЕТРЫ СКОРОСТИ ====================

DELAY_MIN: float = 0.3           # Минимальная задержка между запросами (сек)
DELAY_MAX: float = 1.2           # Максимальная задержка
APPS_PER_QUERY: int = 25         # Приложений на один поисковый запрос
MAX_QUERIES_PER_CATEGORY: int = 3  # Сколько поисковых запросов использовать

# ==================== ФАЙЛЫ ====================

MASTER_FILE: str = "app_discovery_master.csv"
GP_OUTPUT_PREFIX: str = "gp_results"
AS_OUTPUT_PREFIX: str = "as_results"

# ==================== GOOGLE PLAY СПЕЦИФИКА ====================

GP_CATEGORY_MAP: Dict[str, str] = {
    "GAME_ACTION": "GAME_ACTION",
    "GAME_ADVENTURE": "GAME_ADVENTURE",
    "GAME_ARCADE": "GAME_ARCADE",
    "GAME_BOARD": "GAME_BOARD",
    "GAME_CARD": "GAME_CARD",
    "GAME_CASINO": "GAME_CASINO",
    "GAME_CASUAL": "GAME_CASUAL",
    "GAME_EDUCATIONAL": "GAME_EDUCATIONAL",
    "GAME_MUSIC": "GAME_MUSIC",
    "GAME_PUZZLE": "GAME_PUZZLE",
    "GAME_RACING": "GAME_RACING",
    "GAME_ROLE_PLAYING": "GAME_ROLE_PLAYING",
    "GAME_SIMULATION": "GAME_SIMULATION",
    "GAME_SPORTS": "GAME_SPORTS",
    "GAME_STRATEGY": "GAME_STRATEGY",
    "GAME_TRIVIA": "GAME_TRIVIA",
    "GAME_WORD": "GAME_WORD",
    "FINANCE": "FINANCE",
    "BUSINESS": "BUSINESS",
    "PRODUCTIVITY": "PRODUCTIVITY",
    "DATING": "DATING",
    "SOCIAL": "SOCIAL",
    "COMMUNICATION": "COMMUNICATION",
    "LIFESTYLE": "LIFESTYLE",
    "HEALTH_FITNESS": "HEALTH_AND_FITNESS",
    "MEDICAL": "MEDICAL",
    "ENTERTAINMENT": "ENTERTAINMENT",
    "PHOTOGRAPHY": "PHOTOGRAPHY",
    "VIDEO_PLAYERS": "VIDEO_PLAYERS",
    "EDUCATION": "EDUCATION",
    "TRAVEL": "TRAVEL_AND_LOCAL",
    "MAPS_NAVIGATION": "MAPS_AND_NAVIGATION",
    "SHOPPING": "SHOPPING",
    "FOOD_DRINK": "FOOD_AND_DRINK",
    "TOOLS": "TOOLS",
    "PERSONALIZATION": "PERSONALIZATION",
    "WEATHER": "WEATHER",
}

# ==================== APP STORE СПЕЦИФИКА ====================

AS_CATEGORY_IDS: Dict[str, int] = {
    "GAME_ACTION": 7001,
    "GAME_ADVENTURE": 7002,
    "GAME_ARCADE": 7003,
    "GAME_BOARD": 7004,
    "GAME_CARD": 7005,
    "GAME_CASINO": 7006,
    "GAME_CASUAL": 7003,  # Same as arcade in AS
    "GAME_EDUCATIONAL": 7007,
    "GAME_MUSIC": 7011,
    "GAME_PUZZLE": 7012,
    "GAME_RACING": 7013,
    "GAME_ROLE_PLAYING": 7014,
    "GAME_SIMULATION": 7015,
    "GAME_SPORTS": 7016,
    "GAME_STRATEGY": 7017,
    "GAME_TRIVIA": 7018,
    "GAME_WORD": 7019,
    "FINANCE": 6015,
    "BUSINESS": 6000,
    "PRODUCTIVITY": 6007,
    "DATING": 6006,
    "SOCIAL": 6005,
    "COMMUNICATION": 6005,  # Same as social
    "LIFESTYLE": 6012,
    "HEALTH_FITNESS": 6013,
    "MEDICAL": 6020,
    "ENTERTAINMENT": 6016,
    "PHOTOGRAPHY": 6008,
    "VIDEO_PLAYERS": 6008,  # Under photo/video
    "EDUCATION": 6017,
    "TRAVEL": 6003,
    "MAPS_NAVIGATION": 6010,
    "SHOPPING": 6024,
    "FOOD_DRINK": 6023,
    "TOOLS": 6002,
    "PERSONALIZATION": 6002,  # Under utilities
    "WEATHER": 6001,
}

# ==================== РЕВЕНЬЮ МУЛЬТИПЛИКАТОРЫ ====================

REVENUE_MULTIPLIERS: Dict[str, Dict[str, float]] = {
    # Отзывы → Установки (min, max)
    "ratios": {
        "GAME_ACTION": (30, 50),
        "GAME_ADVENTURE": (35, 55),
        "GAME_ARCADE": (40, 60),
        "GAME_CASUAL": (45, 70),
        "GAME_RACING": (25, 40),
        "GAME_ROLE_PLAYING": (20, 35),
        "GAME_SIMULATION": (30, 45),
        "GAME_SPORTS": (35, 50),
        "GAME_STRATEGY": (20, 35),
        "FINANCE": (3, 8),
        "BUSINESS": (5, 12),
        "PRODUCTIVITY": (8, 15),
        "DATING": (15, 30),
        "SOCIAL": (50, 100),
        "HEALTH_FITNESS": (10, 20),
        "MEDICAL": (8, 15),
        "DEFAULT": (20, 40),
    },
    
    # ARPU $/месяц (Android)
    "arpu_android": {
        "GAME_ACTION": 1.8,
        "GAME_ADVENTURE": 1.5,
        "GAME_ARCADE": 0.7,
        "GAME_CASUAL": 0.6,
        "GAME_RACING": 1.2,
        "GAME_ROLE_PLAYING": 2.5,
        "GAME_SIMULATION": 1.0,
        "GAME_SPORTS": 1.1,
        "GAME_STRATEGY": 2.0,
        "FINANCE": 6.5,
        "BUSINESS": 4.5,
        "PRODUCTIVITY": 4.0,
        "DATING": 12.0,
        "SOCIAL": 0.5,
        "HEALTH_FITNESS": 3.2,
        "MEDICAL": 2.5,
        "DEFAULT": 1.5,
    },
    
    # ARPU $/месяц (iOS) = Android * 1.4
    "arpu_ios_multiplier": 1.4,
    
    # Retention D30
    "retention": {
        "GAME_ACTION": 0.04,
        "GAME_ADVENTURE": 0.05,
        "GAME_ARCADE": 0.03,
        "GAME_CASUAL": 0.06,
        "GAME_RACING": 0.05,
        "GAME_ROLE_PLAYING": 0.08,
        "GAME_SIMULATION": 0.06,
        "GAME_SPORTS": 0.05,
        "GAME_STRATEGY": 0.07,
        "FINANCE": 0.25,
        "BUSINESS": 0.20,
        "PRODUCTIVITY": 0.22,
        "DATING": 0.18,
        "SOCIAL": 0.12,
        "HEALTH_FITNESS": 0.15,
        "MEDICAL": 0.18,
        "DEFAULT": 0.08,
    }
}
import os

def load_proxies(filename: str = "proxies_free.txt") -> List[str]:
    """Загрузка прокси из файла"""
    try:
        with open(filename, 'r') as f:
            return [l.strip() for l in f if l.strip() and l.startswith('http')]
    except FileNotFoundError:
        return []

PROXY_LIST: List[str] = load_proxies()
PROXY_ROTATE_EVERY: int = 5  # Смена прокси каждые 5 запросов
