#!/usr/bin/env python3
"""Telegram reminders 60 and 30 minutes before a lesson/exam starts.

Reads data/parsed_lessons.json (already filtered to publish_teachers) and data/exams.json.
Env: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID. State (what was already sent): data/notified.json.
Options: --dry-run (print, don't send), --now "YYYY-MM-DD HH:MM" (test, Asia/Almaty time).
Meant to run every ~5 minutes from GitHub Actions (cron is not exact, so a 10-min catch-up window is used).
"""
import argparse, json, os, sys, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TZ = timezone(timedelta(hours=5))  # Asia/Almaty, UTC+5
OFFSETS = (60, 30)   # minutes before start
LATE = 10            # still send if the run was delayed by up to this many minutes
DAYS = ["Понедельник","Вторник","Среда","Четверг","Пятница","Суббота","Воскресенье"]

def load(name, default):
    p = ROOT / "data" / name
    return json.load(open(p, encoding="utf-8")) if p.exists() else default

def events(now):
    """Today's events as (start datetime, key, text)."""
    today = now.date()
    day = DAYS[today.weekday()]
    out = []
    for l in load("parsed_lessons.json", []):
        if l["day"] != day: continue
        h, m = map(int, l["start"].split(":"))
        start = datetime(today.year, today.month, today.day, h, m, tzinfo=TZ)
        text = f'{l["type"]}: {l["discipline"]}\n{l["group"]} · ауд. {l["room"]} · {l["start"]}–{l["end"]}'
        out.append((start, f'L|{today}|{l["start"]}|{l["room"]}|{l["group"]}|{l["discipline"]}', text, "Занятие"))
    for e in load("exams.json", []):
        if e["date"] != str(today): continue
        h, m = map(int, e["start"].split(":"))
        start = datetime(today.year, today.month, today.day, h, m, tzinfo=TZ)
        where = "онлайн" if e.get("online") else f'ауд. {e["room"]}'
        text = f'Экзамен: {e["discipline"]}\n{e["group"]} · {where} · {e["start"]}–{e["end"]}'
        out.append((start, f'E|{today}|{e["start"]}|{e["room"]}|{e["group"]}|{e["discipline"]}', text, "Экзамен"))
    return out

def send(token, chat, text):
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--now")
    ap.add_argument("--test", action="store_true", help="send one test message and exit")
    a = ap.parse_args()
    if a.test:
        token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
        if not (token and chat):
            sys.exit("ERROR: secrets TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID are empty or missing")
        send(token, chat, "✅ Тест: напоминания о занятиях подключены")
        print("test message sent")
        return
    now = datetime.strptime(a.now, "%Y-%m-%d %H:%M").replace(tzinfo=TZ) if a.now else datetime.now(TZ)

    state_path = ROOT / "data" / "notified.json"
    state = json.load(open(state_path, encoding="utf-8")) if state_path.exists() else {}
    today = str(now.date())
    state = {k: v for k, v in state.items() if v >= today}  # drop old entries

    # group by (offset, start time) so simultaneous lessons go in one message
    due = {}
    for start, key, text, kind in events(now):
        mins = (start - now).total_seconds() / 60
        for off in OFFSETS:
            # due when we are between `off` and `off - LATE` minutes before start (and start is still ahead)
            if off - LATE < mins <= off and mins > 0:
                sk = f"{key}|{off}"
                if sk in state: continue
                due.setdefault((off, start), []).append((sk, text, kind))

    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    for (off, start), items in sorted(due.items(), key=lambda kv: kv[0][1]):
        mins_left = max(1, round((start - now).total_seconds() / 60))
        head = f'⏰ Через {mins_left} мин ({start:%H:%M})'
        msg = head + "\n\n" + "\n\n".join(t for _, t, _ in items)
        if a.dry_run or not (token and chat):
            print(("[dry-run] " if a.dry_run else "[no TELEGRAM_* env] ") + msg + "\n")
            if not a.dry_run: continue
        else:
            send(token, chat, msg)
            print(f"sent: {start:%H:%M} (-{off})")
        for sk, _, _ in items:
            state[sk] = today
    if not a.dry_run:
        json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)

if __name__ == "__main__":
    main()
