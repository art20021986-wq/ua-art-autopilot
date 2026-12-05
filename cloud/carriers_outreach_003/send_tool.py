"""Очередь рассылки перевозчикам с автовозами (CARRIERS-OUTREACH-003).

Лимиты владельца (05.12.2026): не больше 5 писем в час (было 3) и 20 в день (UTC-сутки).

python3 send_tool.py next          -> JSON: письма, которые можно отправить сейчас (с учётом лимитов)
python3 send_tool.py mark EMAIL ST -> статус: sent (время ставится само) / failed:<причина> / refused
python3 send_tool.py stats         -> отправлено сегодня / всего / осталось
"""
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUEUE = HERE / "queue.csv"
LETTER = HERE / "letter.md"
PER_HOUR, PER_DAY = 5, 20


def load():
    with QUEUE.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(rows):
    with QUEUE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def sent_times(rows):
    return [datetime.fromisoformat(r["status"][5:]) for r in rows if r["status"].startswith("sent:")]


def letter():
    text = LETTER.read_text(encoding="utf-8")
    subj = dict(re.findall(r"^(Тема RU|Subject EN): (.+)$", text, re.M))
    ru = text.split("## RU\n", 1)[1].split("\n## EN", 1)[0].strip()
    en = text.split("## EN", 1)[1].split("\n", 1)[1].strip()
    return subj["Тема RU"], subj["Subject EN"], ru, en


def allowed_now(rows, now):
    times = sent_times(rows)
    today = sum(t.date() == now.date() for t in times)
    hour = sum(t.replace(minute=0, second=0, microsecond=0) == now.replace(minute=0, second=0, microsecond=0) for t in times)
    return max(0, min(PER_HOUR - hour, PER_DAY - today))


def main(argv):
    rows = load()
    now = datetime.now(timezone.utc)
    cmd = argv[1]
    if cmd == "next":
        s_ru, s_en, ru, en = letter()
        out = []
        for r in [r for r in rows if not r["status"]][: allowed_now(rows, now)]:
            if r["lang"] == "RU":
                out.append({"email": r["email"], "subject": s_ru, "body": ru})
            else:
                out.append({"email": r["email"], "subject": f"{s_en} / {s_ru}", "body": f"{en}\n\n---\n\n{ru}"})
        print(json.dumps(out, ensure_ascii=False))
    elif cmd == "mark":
        email, st = argv[2].lower(), argv[3]
        if st == "sent":
            st = "sent:" + now.isoformat(timespec="seconds")
        hit = [r for r in rows if r["email"].lower() == email]
        if not hit:
            sys.exit(f"нет в очереди: {email}")
        for r in hit:
            r["status"] = st
        save(rows)
    elif cmd == "stats":
        times = sent_times(rows)
        print(json.dumps({
            "sent_today": sum(t.date() == now.date() for t in times),
            "sent_total": len(times),
            "left": sum(not r["status"] for r in rows),
            "other": sum(bool(r["status"]) and not r["status"].startswith("sent:") for r in rows),
        }, ensure_ascii=False))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
