"""Casos, mensajes y transiciones almacenados en SQLite."""
from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3

from triage import classify

RECEIVED = "Recibido"
ACTIVE = "En atención"
CLOSED = "Resuelto"
STATES = (RECEIVED, ACTIVE, CLOSED)
EXAMPLES = (
    ("Quisiera revisar los horarios disponibles para mi matrícula.", RECEIVED, ""),
    ("No figura el pago de la cuota del curso en mi cuenta.", ACTIVE, ""),
    ("Necesito saber dónde consultar actividades de bienestar.", CLOSED,
     "Consulta el canal de atención estudiantil de tu institución para confirmar las opciones disponibles."),
)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Cases:
    def __init__(self, path, seed=True):
        self.path = path
        with self.db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS cases (
                    id INTEGER PRIMARY KEY, category TEXT NOT NULL, area TEXT NOT NULL,
                    priority TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL,
                    updated TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id),
                    role TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS message_case ON messages(case_id, id);
            """)
            db.execute("BEGIN IMMEDIATE")
            if seed and not db.execute("SELECT 1 FROM cases LIMIT 1").fetchone():
                for question, state, answer in EXAMPLES:
                    case_id = self.insert_case(db, question, now())
                    if state != RECEIVED:
                        self.change_state(db, case_id, state, now())
                        self.insert_message(db, case_id, "system", "Un asesor tomó el caso.", now())
                    if answer:
                        self.insert_message(db, case_id, "advisor", answer, now())
                        self.insert_message(db, case_id, "system", "El caso se marcó como resuelto.", now())

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def record(db, uid):
        case = db.execute("SELECT * FROM cases WHERE id=?", (uid,)).fetchone()
        if case is None:
            raise LookupError("No encontramos un caso con ese código.")
        return dict(case)

    @staticmethod
    def insert_message(db, uid, role, message, timestamp):
        db.execute("INSERT INTO messages VALUES (NULL, ?, ?, ?, ?)", (uid, role, message, timestamp))

    @staticmethod
    def change_state(db, uid, state, timestamp):
        db.execute("UPDATE cases SET state=?, updated=? WHERE id=?", (state, timestamp, uid))

    def insert_case(self, db, message, stamp):
        category, area, priority = classify(message)
        result = db.execute("INSERT INTO cases VALUES (NULL, ?, ?, ?, ?, ?, ?)",
                            (category, area, priority, RECEIVED, stamp, stamp))
        uid = result.lastrowid
        self.insert_message(db, uid, "student", message, stamp)
        self.insert_message(db, uid, "system",
                            f"Consulta recibida. Área asignada: {area}. Prioridad: {priority}.", stamp)
        return uid

    def create(self, message):
        with self.db() as db:
            return self.insert_case(db, message, now())

    def detail(self, uid):
        with self.db() as db:
            db.execute("BEGIN")
            item = self.record(db, uid)
            item["messages"] = [
                dict(row) for row in db.execute(
                    "SELECT role, body, created FROM messages WHERE case_id=? ORDER BY id", (uid,)
                )
            ]
            return item

    def rows(self):
        with self.db() as db:
            records = db.execute("""
                SELECT c.* FROM cases AS c
                ORDER BY (state='Resuelto'), (priority='Alta') DESC, id DESC
            """)
            return [dict(row) for row in records]

    def follow_up(self, uid, message):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            item = self.record(db, uid)
            if item["state"] == CLOSED:
                raise ValueError("El caso está resuelto. Registra una nueva consulta para continuar.")
            stamp = now()
            self.insert_message(db, uid, "student", message, stamp)
            self.change_state(db, uid, item["state"], stamp)

    def take(self, uid):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            item = self.record(db, uid)
            if item["state"] != RECEIVED:
                raise ValueError("Solo puedes tomar casos recibidos.")
            stamp = now()
            self.change_state(db, uid, ACTIVE, stamp)
            self.insert_message(db, uid, "system", "Un asesor tomó el caso.", stamp)

    def resolve(self, uid, response):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            item = self.record(db, uid)
            if item["state"] != ACTIVE:
                raise ValueError("Toma el caso antes de resolverlo.")
            stamp = now()
            self.insert_message(db, uid, "advisor", response, stamp)
            self.change_state(db, uid, CLOSED, stamp)
            self.insert_message(db, uid, "system", "El caso se marcó como resuelto.", stamp)
