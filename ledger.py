"""Hash-chained SQLite evidence ledger (append-only, tamper-evident)."""
import sqlite3, hashlib, json, time
class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, payload TEXT, prev TEXT, hash TEXT)")
    def add(self, kind, payload):
        row = self.db.execute("SELECT hash FROM entries ORDER BY id DESC LIMIT 1").fetchone()
        prev = row[0] if row else "GENESIS"
        p = json.dumps(payload, sort_keys=True); ts = time.time()
        h = hashlib.sha256(f"{prev}|{ts}|{kind}|{p}".encode()).hexdigest()
        self.db.execute("INSERT INTO entries(ts,kind,payload,prev,hash) VALUES(?,?,?,?,?)", (ts, kind, p, prev, h))
        self.db.commit(); return h
    def entries(self, kind=None):
        q = "SELECT id,ts,kind,payload FROM entries" + (" WHERE kind=?" if kind else "") + " ORDER BY id"
        return [(i, ts, k, json.loads(p)) for i, ts, k, p in self.db.execute(q, (kind,) if kind else ())]
    def verify(self):
        prev = "GENESIS"
        for id_, ts, kind, p, pv, h in self.db.execute("SELECT id,ts,kind,payload,prev,hash FROM entries ORDER BY id"):
            if pv != prev or hashlib.sha256(f"{pv}|{ts}|{kind}|{p}".encode()).hexdigest() != h:
                return False, id_
            prev = h
        return True, None
    def head(self):
        r = self.db.execute("SELECT hash FROM entries ORDER BY id DESC LIMIT 1").fetchone()
        return r[0] if r else None
