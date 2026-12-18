#!/usr/bin/env python3
"""
HH.ru Job Monitor — QA вакансии через RSS
Отправляет новые вакансии в Telegram, избегает дублей через SQLite
"""

import requests
import feedparser
import sqlite3
import time
import re
import logging
from datetime import datetime

# ============================================================
# SETTINGS (secrets are read from the .env file, never hardcoded)
# ============================================================

import os
import sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv is optional, plain environment variables also work

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
    sys.exit("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the .env file (see .env.example)")

CHECK_INTERVAL_MINUTES = 30             # как часто проверять
DB_PATH = "hh_vacancies.db"

# Поисковые запросы
SEARCH_QUERIES = [
    "тестировщик",
    "QA engineer",
    "manual QA",
    "инженер по тестированию",
]

# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("hh_monitor.log"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# ============================================================
# БАЗА ДАННЫХ
# ============================================================

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS seen_vacancies (
            id TEXT PRIMARY KEY,
            title TEXT,
            company TEXT,
            seen_at TEXT
        )
    """)
    conn.commit()
    return conn


def is_seen(conn, vacancy_id):
    cur = conn.execute("SELECT 1 FROM seen_vacancies WHERE id = ?", (vacancy_id,))
    return cur.fetchone() is not None


def mark_seen(conn, vacancy_id, title, company):
    conn.execute(
        "INSERT OR IGNORE INTO seen_vacancies VALUES (?, ?, ?, ?)",
        (vacancy_id, title, company, datetime.now().isoformat())
    )
    conn.commit()

# ============================================================
# RSS ПАРСИНГ
# ============================================================

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

RSS_BASE = "https://hh.ru/search/vacancy/rss"

def build_rss_url(query):
    params = (
        f"?text={requests.utils.quote(query)}"
        f"&schedule=remote"
        f"&experience=noExperience"
        f"&experience=between1And3"
    )
    return RSS_BASE + params


def parse_description(desc_html):
    """Извлечь компанию, регион и зарплату из HTML описания."""
    company = "—"
    region  = "—"
    salary  = "не указана"

    m = re.search(r"Вакансия компании:\s*(.+?)</p>", desc_html)
    if m:
        company = m.group(1).strip()

    m = re.search(r"Регион:\s*(.+?)</p>", desc_html)
    if m:
        region = m.group(1).strip()

    m = re.search(r"Предполагаемый уровень.*?:\s*(.+?)</p>", desc_html)
    if m:
        sal = m.group(1).strip()
        if sal.lower() != "не указан":
            salary = sal

    return company, region, salary


def fetch_vacancies(query):
    url = build_rss_url(query)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)
        log.info(f"[{query}] Получено: {len(feed.entries)} вакансий")
        return feed.entries
    except Exception as e:
        log.error(f"Ошибка RSS [{query}]: {e}")
        return []

# ============================================================
# TELEGRAM
# ============================================================

def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
    except Exception as e:
        log.error(f"Ошибка Telegram: {e}")


def format_vacancy(entry):
    title = entry.get("title", "—")
    link  = entry.get("link", "")
    desc  = entry.get("description", "")

    company, region, salary = parse_description(desc)

    return (
        f"🆕 <b>{title}</b>\n"
        f"🏢 {company}\n"
        f"📍 {region} | 💰 {salary}\n"
        f"🔗 <a href='{link}'>Открыть вакансию</a>"
    )

# ============================================================
# ГЛАВНЫЙ ЦИКЛ
# ============================================================

def vacancy_id_from_link(link):
    """Извлечь ID вакансии из ссылки."""
    m = re.search(r"/vacancy/(\d+)", link)
    return m.group(1) if m else link


def check_once(conn):
    new_count = 0
    seen_ids = set()

    for query in SEARCH_QUERIES:
        entries = fetch_vacancies(query)
        for entry in entries:
            link = entry.get("link", "")
            vid  = vacancy_id_from_link(link)

            if not vid or vid in seen_ids:
                continue
            seen_ids.add(vid)

            if is_seen(conn, vid):
                continue

            desc = entry.get("description", "")
            company, _, _ = parse_description(desc)

            msg = format_vacancy(entry)
            send_telegram(msg)
            mark_seen(conn, vid, entry.get("title", ""), company)
            new_count += 1
            time.sleep(0.5)

        time.sleep(2)  # пауза между запросами

    log.info(f"Прогон завершён. Новых вакансий: {new_count}")
    return new_count


def main():
    log.info("HH RSS Monitor запущен")
    send_telegram(
        f"✅ <b>HH Monitor запущен</b>\n"
        f"Буду присылать новые QA вакансии каждые {CHECK_INTERVAL_MINUTES} минут.\n"
        f"Запросы: {', '.join(SEARCH_QUERIES)}"
    )

    conn = init_db()

    while True:
        try:
            check_once(conn)
        except Exception as e:
            log.error(f"Ошибка в главном цикле: {e}")

        log.info(f"Следующая проверка через {CHECK_INTERVAL_MINUTES} минут...")
        time.sleep(CHECK_INTERVAL_MINUTES * 60)


if __name__ == "__main__":
    main()
