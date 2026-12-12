"""The API container of DriveSlot (Lab 4): turns HTTP requests into calls of lessons.py, and results into answers.

Start:  py src/api.py      (macOS / Linux: python3 src/api.py)
"""

import json
import os
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

import db as database
import lessons

DB_PATH = os.environ.get("DRIVESLOT_DB", os.path.join(os.path.dirname(__file__), "..", "driveslot.db"))
PORT = int(os.environ.get("DRIVESLOT_PORT", "8000"))
EVENTS = {"confirm": "confirm", "cancel": "cancel", "complete": "complete", "no-show": "markNoShow"}  # URL -> event


class Handler(BaseHTTPRequestHandler):
    db = None

    def _answer(self, status, body):
        data = json.dumps(body, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(length) or b"{}")

    def _run(self, action):
        try:
            status, body = action()
        except lessons.NotFound as e:
            status, body = 404, {"error": str(e)}
        except lessons.NotAllowed as e:  # an extension of the use case or a "reject" cell: 409, not a crash
            status, body = 409, {"error": str(e)}
            if e.details is not None:
                body["details"] = e.details
        except (ValueError, KeyError, TypeError) as e:
            status, body = 400, {"error": f"bad request: {e}"}
        self._answer(status, body)

    def do_GET(self):
        if self.path == "/slots":                                          # UC1 Find Free Slot
            return self._run(lambda: (200, lessons.free_slots(self.db)))
        match = re.fullmatch(r"/lessons/(\d+)", self.path)
        if match:
            return self._run(lambda: (200, lessons.get(self.db, int(match[1]))))
        self._answer(404, {"error": "unknown address"})

    def do_POST(self):
        if self.path == "/lessons":                                        # UC2 Book Lesson
            def book():
                body = self._body()
                return 201, lessons.book(self.db, int(body["learnerId"]), int(body["slotId"]), str(body["pickupPoint"]))
            return self._run(book)
        match = re.fullmatch(r"/lessons/(\d+)/(confirm|cancel|complete|no-show)", self.path)  # UC3, UC5, UC6
        if match:
            return self._run(lambda: (200, lessons.change(self.db, int(match[1]), EVENTS[match[2]])))
        self._answer(404, {"error": "unknown address"})


def main():
    Handler.db = database.connect(DB_PATH)
    server = HTTPServer(("localhost", PORT), Handler)
    print(f"DriveSlot API on http://localhost:{PORT}  (database: {os.path.abspath(DB_PATH)})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
