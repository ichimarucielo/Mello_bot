"""One private SQLite queue, with a single process owning recovery and execution."""
import json
import os
import sqlite3
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from uuid import uuid4

ACTIVE = ("validando", "processando", "verificando")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, root):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        with self.tx() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs(
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, fingerprint TEXT NOT NULL,
                    created TEXT NOT NULL, updated TEXT NOT NULL, state TEXT NOT NULL,
                    params TEXT NOT NULL, controls TEXT, result TEXT, error TEXT);
                CREATE INDEX IF NOT EXISTS by_owner ON jobs(owner, fingerprint);
                CREATE TABLE IF NOT EXISTS events(
                    seq INTEGER PRIMARY KEY, job TEXT, at TEXT, action TEXT);
            """)

    @contextmanager
    def tx(self):
        with closing(sqlite3.connect(self.root / "pilot.sqlite", timeout=15)) as db:
            db.row_factory = sqlite3.Row
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db

    @contextmanager
    def exclusive(self):
        with (self.root / "worker.lock").open("a+b") as f:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.tx() as db:
                for row in db.execute("SELECT id FROM jobs WHERE state IN (?,?,?)", ACTIVE).fetchall():
                    self.change(db, row["id"], "interrompido", error="Serviço reiniciado. Envie de novo após revisar o histórico.")
            yield

    @staticmethod
    def log(db, jid, action):
        db.execute("INSERT INTO events(job,at,action) VALUES(?,?,?)", (jid, now(), action))

    def change(self, db, jid, state, **fields):
        if not fields.keys() <= {"controls", "error", "result"}:
            raise ValueError("Invalid field")
        assignments = "".join(f", {key}=?" for key in fields)
        db.execute(f"UPDATE jobs SET state=?, updated=?{assignments} WHERE id=?",
                   (state, now(), *fields.values(), jid))
        self.log(db, jid, state)

    def submit(self, owner, fingerprint, params, staging):
        with self.tx() as db:
            previous = db.execute("""SELECT id FROM jobs WHERE owner=? AND fingerprint=?
                AND state NOT IN ('falhou','interrompido','inválido') ORDER BY rowid DESC LIMIT 1""",
                                  (owner, fingerprint)).fetchone()
            if previous:
                self.log(db, previous[0], "reenvio evitado")
                return previous[0]
            jid = uuid4().hex
            staging.rename(self.root / jid)
            db.execute("INSERT INTO jobs(id,owner,fingerprint,created,updated,state,params) VALUES(?,?,?,?,?,?,?)",
                       (jid, owner, fingerprint, now(), now(), "recebido", json.dumps(params)))
            self.log(db, jid, "recebido")
            return jid

    def get(self, owner, jid):
        with self.tx() as db:
            row = db.execute("SELECT * FROM jobs WHERE owner=? AND id=?", (owner, jid)).fetchone()
            if not row:
                raise KeyError(jid)
            item = dict(row)
            for key in ("controls", "result", "params"):
                item[key] = json.loads(item[key] or "null")
            item["events"] = db.execute("SELECT at,action FROM events WHERE job=? ORDER BY seq", (jid,)).fetchall()
            return item

    def history(self, owner):
        with self.tx() as db:
            return db.execute("SELECT id,state,created FROM jobs WHERE owner=? ORDER BY rowid DESC", (owner,)).fetchall()

    def confirm(self, owner, jid):
        with self.tx() as db:
            row = db.execute("SELECT state FROM jobs WHERE owner=? AND id=?", (owner, jid)).fetchone()
            if not row:
                raise KeyError(jid)
            if row[0] == "aguardando confirmação":
                self.change(db, jid, "na fila")

    def claim(self):
        with self.tx() as db:
            row = db.execute("""SELECT * FROM jobs WHERE state IN ('recebido','na fila')
                ORDER BY updated,rowid LIMIT 1""").fetchone()
            if row:
                self.change(db, row["id"], "validando" if row["state"] == "recebido" else "processando")
            return row

    def finish(self, jid, state, **fields):
        with self.tx() as db:
            self.change(db, jid, state, **fields)
