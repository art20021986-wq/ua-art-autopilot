"""Очередь рассылки письма про автовозы (LOGISTICS-GE-UA-001).

python3 queue_tool.py next N        -> JSON: следующие N неотправленных {email, subject, html}
python3 queue_tool.py mark EMAIL ST  -> отметить статус (sent / failed:<причина>)
python3 queue_tool.py stats          -> сколько отправлено / осталось
Другая очередь: переменная QUEUE_DIR=<папка с queue.csv и templates.json>.
"""
import csv
import json
import os
import sys
from pathlib import Path

HERE = Path(os.environ.get("QUEUE_DIR") or Path(__file__).resolve().parent)
QUEUE = HERE / "queue.csv"
TEMPLATES = HERE / "templates.json"


def load():
    with QUEUE.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(rows):
    with QUEUE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(argv):
    rows = load()
    cmd = argv[1]
    if cmd == "next":
        tpl = json.loads(TEMPLATES.read_text(encoding="utf-8"))
        n = int(argv[2])
        out = [
            {"email": r["email"], "subject": tpl[r["lang"]]["subject"], "html": tpl[r["lang"]]["html"]}
            for r in rows if not r["status"]
        ][:n]
        print(json.dumps(out, ensure_ascii=False))
    elif cmd == "mark":
        email, status = argv[2], argv[3]
        hit = [r for r in rows if r["email"].lower() == email.lower()]
        if not hit:
            sys.exit(f"нет в очереди: {email}")
        for r in hit:
            r["status"] = status
        save(rows)
    elif cmd == "stats":
        sent = sum(r["status"] == "sent" for r in rows)
        pending = sum(not r["status"] for r in rows)
        print(json.dumps({"total": len(rows), "sent": sent, "pending": pending}))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
