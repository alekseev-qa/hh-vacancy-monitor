# HH Vacancy Monitor

A small Python script that watches HeadHunter (hh.ru) for new remote QA vacancies and sends them to a Telegram chat. Built with the help of Claude as part of my job search automation.

## What it does

- Reads the hh.ru RSS search feed for several queries (for example "QA engineer", "manual QA") with the remote schedule and entry-level experience filters
- Skips vacancies it has already sent, using a local SQLite database
- Sends each new vacancy to Telegram with the title, company, region, salary and a link
- Repeats the check every 30 minutes

## Setup

1. Create a Telegram bot with @BotFather and copy its token. Get your chat id from @userinfobot.
2. Install the dependencies:

   ```
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and fill in the token and chat id.
4. Run:

   ```
   python hh_monitor_rss.py
   ```

Search queries and the check interval are set at the top of `hh_monitor_rss.py` (`SEARCH_QUERIES`, `CHECK_INTERVAL_MINUTES`).

## Notes

- Secrets are read from `.env`, which is excluded from the repository by `.gitignore`.
- The script relies on the public hh.ru RSS endpoint. If HeadHunter changes or closes it, the fetch step will need to move to the official API.
- Stack: Python, requests, feedparser, SQLite, Telegram Bot API.

## Author

Aleksei Alekseev, QA engineer. Contact: al.alekseev94@gmail.com
