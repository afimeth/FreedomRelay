#!/usr/bin/env python3
"""FreedomRelay local budget ledger. No tunnel/routing changes; all amounts are bytes.
Reservations must be made BEFORE transport. Transport MUST stop at reservation limit.
"""
import argparse, json, os, sqlite3, sys, time
from pathlib import Path
DB = Path(os.environ.get("FREEDOMRELAY_DB") or Path(__file__).with_name("state.sqlite3"))
DEFAULT_LIMIT = 1_000_000_000
def connect(path=DB):
    c=sqlite3.connect(path, isolation_level=None, timeout=8)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=8000")
    c.executescript("""CREATE TABLE IF NOT EXISTS budget (
      id INTEGER PRIMARY KEY CHECK(id=1), lim INTEGER NOT NULL CHECK(lim>0),
      used INTEGER NOT NULL DEFAULT 0 CHECK(used>=0),
      reserved INTEGER NOT NULL DEFAULT 0 CHECK(reserved>=0),
      CHECK(used+reserved<=lim));
    CREATE TABLE IF NOT EXISTS flows (
      id TEXT PRIMARY KEY, class TEXT NOT NULL, reserved INTEGER NOT NULL CHECK(reserved>=0),
      used INTEGER NOT NULL DEFAULT 0 CHECK(used>=0),
      status TEXT NOT NULL CHECK(status IN ('reserved','settled','cancelled')),
      created INTEGER NOT NULL, finished INTEGER);""")
    return c
def atomic(c,fn):
    c.execute("BEGIN IMMEDIATE")
    try:
        value=fn(); c.execute("COMMIT"); return value
    except Exception:
        c.execute("ROLLBACK"); raise
def out(data):
    print(json.dumps(data,sort_keys=True))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",type=Path,default=DB)
    sub=p.add_subparsers(dest="op",required=True)
    a=sub.add_parser("init"); a.add_argument("--limit",type=int,default=DEFAULT_LIMIT)
    sub.add_parser("status")
    a=sub.add_parser("reserve"); a.add_argument("flow"); a.add_argument("amount",type=int); a.add_argument("--class",dest="kind",default="selective")
    a=sub.add_parser("settle"); a.add_argument("flow"); a.add_argument("actual",type=int)
    a=sub.add_parser("cancel"); a.add_argument("flow")
    a=p.parse_args(); c=connect(a.db)
    def run():
        if a.op=="init":
            if a.limit<=0: raise ValueError("positive limit required")
            c.execute("INSERT OR IGNORE INTO budget(id,lim) VALUES(1,?)",(a.limit,))
        else:
            b=c.execute("SELECT lim,used,reserved FROM budget WHERE id=1").fetchone()
            if not b: raise ValueError("run init first")
            limit,used,reserved=b
            if a.op=="reserve":
                if a.amount<=0: raise ValueError("reservation must be positive")
                if len(a.flow)>128: raise ValueError("flow ID too long")
                if a.amount>limit-used-reserved: raise ValueError("BUDGET_DENIED")
                c.execute("INSERT INTO flows(id,class,reserved,status,created) VALUES(?, ?, ?, 'reserved', ?)",
                          (a.flow,a.kind,a.amount,int(time.time())))
                c.execute("UPDATE budget SET reserved=reserved+? WHERE id=1",(a.amount,))
            elif a.op in ("settle","cancel"):
                f=c.execute("SELECT reserved,status FROM flows WHERE id=?",(a.flow,)).fetchone()
                if not f or f[1]!="reserved": raise ValueError("UNKNOWN_OR_CLOSED_FLOW")
                n=0 if a.op=="cancel" else a.actual
                if n<0 or n>f[0]: raise ValueError("ACTUAL_EXCEEDS_RESERVED: terminate transport before overrun")
                c.execute("UPDATE budget SET reserved=reserved-?,used=used+? WHERE id=1",(f[0],n))
                c.execute("UPDATE flows SET used=?,status=?,finished=? WHERE id=?",
                          (n,"cancelled" if a.op=="cancel" else "settled",int(time.time()),a.flow))
        b=c.execute("SELECT lim,used,reserved FROM budget WHERE id=1").fetchone()
        if b: out({"limit":b[0],"used":b[1],"reserved":b[2],"available":b[0]-b[1]-b[2],
                  "flows":dict(c.execute("SELECT status,count(*) FROM flows GROUP BY status").fetchall())})
    try: atomic(c,run)
    except (sqlite3.Error,ValueError) as e:
        print("DENIED:",str(e),file=sys.stderr);sys.exit(2)
if __name__=="__main__": main()
