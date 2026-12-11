#!/usr/bin/env python3
import json, subprocess, sys, tempfile
from pathlib import Path
ctl=Path(__file__).with_name("budget.py")
with tempfile.TemporaryDirectory() as d:
 db=str(Path(d)/"t.sqlite")
 def call(*args,ok=True):
  p=subprocess.run([sys.executable,str(ctl),"--db",db,*map(str,args)],text=True,capture_output=True)
  assert (p.returncode==0)==ok,(args,p.stdout,p.stderr)
  return json.loads(p.stdout) if ok else p.stderr
 assert call("init","--limit",100)["available"]==100
 assert call("reserve","flow-a",75)["reserved"]==75
 assert "BUDGET_DENIED" in call("reserve","other",26,ok=False)
 assert "ACTUAL_EXCEEDS_RESERVED" in call("settle","flow-a",76,ok=False)
 assert call("status")["reserved"]==75
 assert call("settle","flow-a",30)["available"]==70
 assert "UNKNOWN_OR_CLOSED_FLOW" in call("settle","flow-a",10,ok=False)
 assert call("reserve","other",70)["available"]==0
 assert "BUDGET_DENIED" in call("reserve","overflow",1,ok=False)
 assert call("cancel","other")["available"]==70
 assert call("status")["used"]==30
 assert "UNKNOWN_OR_CLOSED_FLOW" in call("cancel","other",ok=False)
 print("PASS: 10 invariants / transactional reservation, hard rejection, bounded settlement, cancellation")
