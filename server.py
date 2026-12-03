"""API HTTP y servidor local de UTP+Chat."""
import argparse
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

import advisor
import ai
import chat
from guard import check_ticket
from store import ACTIVE, Cases

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
WEB = Path(__file__).resolve().parent / "web"
CASE_ROUTE = re.compile(r"/api/cases/([1-9][0-9]{0,9})(?:/(follow-up|take|draft|resolve))?$")
CSV_FIELDS = ("id", "category", "area", "priority", "state", "created", "updated")


class CampusServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store):
        self.store = store
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, data, mime, *, attachment=False):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if attachment:
            self.send_header("Content-Disposition", 'attachment; filename="casos-utp-chat.csv"')
        self.end_headers()
        self.wfile.write(data)

    def reply(self, status, payload):
        self.send_data(status, json.dumps(payload, ensure_ascii=False).encode(),
                       "application/json; charset=utf-8")

    def payload(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8000 or self.headers.get_content_type() != "application/json":
                raise ValueError()
            result = json.loads(self.rfile.read(length))
            if not isinstance(result, dict):
                raise ValueError()
            return result
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("Envía un objeto JSON válido de hasta 8 KB.") from error

    @staticmethod
    def message(payload, key, minimum=8):
        value = payload.get(key)
        if not isinstance(value, str) or not minimum <= len(value.strip()) <= 1200:
            raise ValueError(f"Escribe un mensaje de {minimum} a 1 200 caracteres.")
        return value.strip()

    def do_GET(self):
        path = urlsplit(self.path).path
        store = self.server.store
        match = CASE_ROUTE.fullmatch(path)
        try:
            if path in ASSETS:
                filename, mime = ASSETS[path]
                return self.send_data(200, (WEB / filename).read_bytes(), mime)
            if path == "/health":
                return self.reply(200, {"status": "ok"})
            if path == "/api/cases":
                return self.reply(200, {"cases": store.rows()})
            if path == "/api/cases.csv":
                sheet = StringIO(newline="")
                writer = csv.DictWriter(sheet, fieldnames=CSV_FIELDS)
                writer.writeheader()
                writer.writerows(store.rows())
                return self.send_data(200, sheet.getvalue().encode("utf-8-sig"),
                                      "text/csv; charset=utf-8", attachment=True)
            if match and match[2] is None:
                return self.reply(200, store.detail(int(match[1])))
            self.reply(404, {"error": "Ruta inexistente."})
        except LookupError as error:
            self.reply(404, {"error": str(error)})

    def do_POST(self):
        path = urlsplit(self.path).path
        store = self.server.store
        match = CASE_ROUTE.fullmatch(path)
        try:
            if path == "/api/chat":
                data = self.payload()
                topic = data.get("topic", "")
                answer = chat.generate(self.message(data, "message", 2), topic if isinstance(topic, str) else "")
                return self.reply(200, answer)
            if path == "/api/cases":
                uid = store.create(check_ticket(self.message(self.payload(), "message")))
                return self.reply(201, store.detail(uid))
            if not match or not match[2]:
                return self.reply(404, {"error": "Ruta inexistente."})
            uid, action = int(match[1]), match[2]
            data = self.payload()
            if action == "draft":
                item = store.detail(uid)
                if item["state"] != ACTIVE:
                    raise ValueError("Toma el caso antes de redactar la respuesta.")
                return self.reply(200, advisor.generate(item))
            if action == "follow-up":
                store.follow_up(uid, check_ticket(self.message(data, "message")))
            elif action == "take":
                store.take(uid)
            else:
                store.resolve(uid, check_ticket(self.message(data, "response")))
            self.reply(200, store.detail(uid))
        except LookupError as error:
            self.reply(404, {"error": str(error)})
        except ValueError as error:
            self.reply(400, {"error": str(error)})


def main():
    ai.configure_dotenv(Path(__file__).resolve().parent / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", type=Path, default=Path(os.getenv("CAMPUS_DB", "data/campus.sqlite3")))
    parser.add_argument("--local-only", action="store_true", help="Usa exclusivamente el modelo local o la guía.")
    args = parser.parse_args()
    if args.local_only:
        os.environ["UTP_AI_MODE"] = "local"
    args.db.parent.mkdir(parents=True, exist_ok=True)
    with CampusServer((args.host, args.port), Cases(args.db)) as server:
        print(f"UTP+Chat en http://{args.host}:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
