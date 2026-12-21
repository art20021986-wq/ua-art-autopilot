"""Очередь рассылки BULGARIA-BROKERS-001 (отправка — Outlook через Claude, по одному адресу).

python3 send_tool.py next        -> следующий адрес или LIMIT/EMPTY (лимиты 5/час, 20/сутки)
python3 send_tool.py body        -> HTML письма (BG + EN) из letter.md
python3 send_tool.py subject     -> тема письма
python3 send_tool.py mark EMAIL STATUS   (sent -> sent:<UTC время>; failed:bounce; refused)
"""
import csv
import html
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DIR = Path(__file__).parent
QUEUE = DIR / "queue.csv"
LETTER = DIR / "letter.md"
PER_HOUR, PER_DAY = 5, 20


def rows():
    with QUEUE.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(data):
    with QUEUE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=data[0].keys())
        w.writeheader()
        w.writerows(data)


def sent_times(data):
    return [datetime.fromisoformat(r["status"][5:]) for r in data if r["status"].startswith("sent:")]


def letter_parts():
    text = LETTER.read_text(encoding="utf-8")
    subject = next(l for l in text.splitlines() if l.startswith("Тема:"))[len("Тема:"):].strip()
    body = text.split("## BG", 1)[1].replace("## EN", "")
    return subject, body.strip()


def to_html(body):
    out, items = [], []
    for block in body.split("\n\n"):
        lines = [l for l in block.strip().splitlines() if l.strip()]
        if not lines:
            continue
        paras, items = [], []
        for l in lines:
            if l.startswith("- "):
                items.append(f"<li>{html.escape(l[2:])}</li>")
            else:
                paras.append(html.escape(l))
        if paras:
            out.append("<p>" + "<br>".join(paras) + "</p>")
        if items:
            out.append("<ul>" + "".join(items) + "</ul>")
    return "".join(out)


def main(argv):
    data = rows()
    cmd = argv[1] if len(argv) > 1 else "next"
    if cmd == "next":
        now = datetime.now(timezone.utc)
        times = sent_times(data)
        if sum(t > now - timedelta(hours=1) for t in times) >= PER_HOUR or \
           sum(t > now - timedelta(days=1) for t in times) >= PER_DAY:
            print("LIMIT")
            return
        nxt = next((r for r in data if r["status"] == "pending"), None)
        print(nxt["email"] if nxt else "EMPTY")
    elif cmd == "subject":
        print(letter_parts()[0])
    elif cmd == "body":
        print(to_html(letter_parts()[1]))
    elif cmd == "mark":
        email, status = argv[2].lower(), argv[3]
        if status == "sent":
            status = "sent:" + datetime.now(timezone.utc).isoformat(timespec="seconds")
        hit = [r for r in data if r["email"] == email]
        if not hit:
            sys.exit("NOT FOUND " + email)
        hit[0]["status"] = status
        save(data)
        print("OK", email, status)
    elif cmd == "stats":
        from collections import Counter
        print(Counter(r["status"].split(":")[0] for r in data))


if __name__ == "__main__":
    main(sys.argv)
