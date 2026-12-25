"""Host-only catalog/dispatch tests: no root, network, model or production."""
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from development_agent.qualified_queue import (parse_catalog,load_catalog,signal_for,root_for,bound_pack,queue_rows,decision,RUNTIME)
from development_agent.scheduler import digest,encode
from qualified_wave import broker_run
from run_development_queue import current_issue

spec=importlib.util.spec_from_file_location("queue_root",Path(__file__).with_name("queue-wave-root.py"))
root=importlib.util.module_from_spec(spec);spec.loader.exec_module(root)

def entry(number,tasks=None):
    return {"issue":number,"request":signal_for(number)["request"],"base_commit":"a"*40,
            "pack_sha256":"b"*64,"harness_sha256":"c"*64,"tasks":tasks or ["A","B"]}

def catalog(*entries):
    return {"schema":1,"runtime_pins":dict.fromkeys(RUNTIME,"d"*64),"entries":list(entries)}

def row(e,status="paused",admitted=False):
    return {"request":e["request"],"instruction":signal_for(e["issue"])["instruction"],"admitted":admitted,"status":status}

def wave(tasks,attempt=1):
    return {"id":attempt,"claimed":True,"tasks":tasks,
            "bindings":{n:{"attempt":attempt,"lease":n.lower()*64} for n in tasks}}

class DevelopmentQueueTests(unittest.TestCase):
    def test_catalog_parity_and_bounds(self):
        good=catalog(entry(97),entry(270,["A"]))
        self.assertEqual(parse_catalog(encode(good).encode()),root.catalog_value(good))
        for bad in (catalog(entry(97),entry(97)),catalog({**entry(97),"request":entry(270)["request"]}),
                    catalog({**entry(97),"tasks":["B"]}),catalog({**entry(97),"issue":True}),
                    catalog({**entry(97),"base_commit":"../"}),{**good,"schema":True},
                    catalog(*(entry(i) for i in range(1,34)))):
            with self.assertRaises((ValueError,RuntimeError)): parse_catalog(encode(bad).encode())
            with self.assertRaises(ValueError): root.catalog_value(bad)

    def test_root_owned_catalog_file_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"catalog.json";p.write_text(encode(catalog()));p.chmod(0o644)
            self.assertEqual(load_catalog(p,uid=os.getuid())[1],catalog())
            p.chmod(0o666)
            with self.assertRaises(ValueError): load_catalog(p,uid=os.getuid())
            p.chmod(0o644)
            q=p.with_name("link");q.symlink_to(p)
            with self.assertRaises(ValueError): load_catalog(q,uid=os.getuid())
            with self.assertRaises(ValueError): parse_catalog(b'{"schema":1,"schema":1}')

    def test_multiple_entries_and_no_duplicate_dispatch(self):
        a,b,c=entry(97),entry(270),entry(912)
        rows={e["request"]:row(e) for e in (a,b,c)}
        self.assertEqual(decision(catalog(a,b),rows)["selected"],a)
        rows[a["request"]]=row(a,"queued",True)
        self.assertEqual(decision(catalog(a,b),rows)["selected"],a)
        rows[a["request"]]=row(a,"awaiting_review",True)
        result=decision(catalog(a,b),rows)
        self.assertEqual(result["selected"],b)
        self.assertEqual(result["unqualified_paused"],1)
        self.assertEqual(len(result["awaiting_review"]),1)
        rows[b["request"]]=row(b,"awaiting_review",True)
        self.assertIsNone(decision(catalog(a,b),rows)["selected"])
        self.assertIsNone(decision(catalog(),rows)["selected"])

    def test_pause_revocation_and_failure_fail_closed(self):
        a,b=entry(97),entry(270)
        rows={a["request"]:row(a,"paused",True),b["request"]:row(b)}
        self.assertIsNone(decision(catalog(a,b),rows)["selected"])
        rows[a["request"]]=row(a,"queued",True)
        with self.assertRaises(ValueError): decision(catalog(b),rows)
        with self.assertRaises(ValueError): decision(catalog(a,b),rows,[a["request"]])
        rows[b["request"]]=row(b,"queued",True)
        with self.assertRaises(ValueError): decision(catalog(a,b),rows)
        rows[a["request"]]=row(a);rows[b["request"]]=row(b)
        self.assertEqual(decision(catalog(a,b),rows,[a["request"]])["selected"],b)

    def test_read_only_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"owner.sqlite";e=entry(97);r=row(e)
            with sqlite3.connect(p) as db:
                db.execute("CREATE TABLE tasks(request TEXT,status TEXT,instruction TEXT)")
                db.execute("INSERT INTO tasks VALUES(?,?,?)",(r["request"],r["status"],r["instruction"]))
                db.execute("INSERT INTO tasks VALUES('not-discovery','paused','example')")
            self.assertEqual(queue_rows(p)[e["request"]]["admitted"],0)
            with sqlite3.connect(p) as db:
                db.execute("CREATE TABLE owner_development_admissions(request TEXT PRIMARY KEY,binding TEXT)")
                db.execute("INSERT INTO owner_development_admissions VALUES(?,?)",(e["request"],"test"))
            before=p.read_bytes()
            self.assertEqual(queue_rows(p)[e["request"]]["admitted"],1)
            self.assertEqual(p.read_bytes(),before)

    def test_pack_and_harness_hash_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);d.chmod(0o700);e=entry(97,["A"]);h=b"trusted"
            e["harness_sha256"]=digest(h)
            p={"request":e["request"],"base_commit":e["base_commit"],"harness_sha256":digest(h),
               "tasks":[{"id":"A"}],"capacity":1}
            raw=encode(p).encode();e["pack_sha256"]=digest(raw)
            (d/"pack.json").write_bytes(raw);(d/"test.mjs").write_bytes(h)
            self.assertEqual(bound_pack(d,e),(raw,h))
            (d/"test.mjs").write_bytes(h+b"x")
            with self.assertRaises(ValueError):bound_pack(d,e)
            (d/"test.mjs").write_bytes(h)
            with self.assertRaises(ValueError):bound_pack(d,{**e,"tasks":["A","B"]})

    def test_broker_scope_and_one_or_two_task_waves(self):
        a,b=entry(97,["A"]),entry(270)
        self.assertEqual(root.wave_key(a["request"],wave(["A"]),a["tasks"]),
                         digest(encode({"request":a["request"],"wave":wave(["A"])}).encode()))
        root.wave_key(b["request"],wave(["B"],2),b["tasks"])
        for e,w in ((a,wave(["B"])),(b,wave(["A"])),(b,wave(["A"],3))):
            with self.assertRaises(ValueError):root.wave_key(e["request"],w,e["tasks"])
        key="e"*64;request={"action":"launch","key":key,"request":a["request"]}
        self.assertEqual(root.request_value(encode(request).encode()),request)
        for bad in ({**request,"request":"../root"},{**request,"argv":["sh"]},{**request,"action":"shell"}):
            with self.assertRaises(ValueError):root.request_value(encode(bad).encode())

    def test_root_peer_checks_exact_launch_and_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);e=entry(97,["A"]);w=wave(["A"]);key=root.wave_key(e["request"],w,e["tasks"])
            lab=root_for(d,e["request"]);lab.mkdir(mode=0o700)
            for p in (d/"fbm-coder-19",d/"owner-task-dispatch",lab/"bin",lab/"jobs",lab/"prepared",lab/"controller"):
                p.mkdir(mode=0o700)
            job=lab/"jobs"/key;job.mkdir(mode=0o700)
            def put(p,raw):
                p.write_bytes(raw);p.chmod(0o600)
            pins={}
            for n in RUNTIME:
                put(lab/"bin"/n,n.encode());pins[n]=digest(n.encode())
            h=b"h";e["harness_sha256"]=digest(h);put(lab/"prepared/test.mjs",h)
            raw=encode({"request":e["request"],"base_commit":e["base_commit"],"harness_sha256":digest(h),
                        "tasks":[{"id":"A"}],"capacity":1}).encode()
            e["pack_sha256"]=digest(raw);put(lab/"prepared/pack.json",raw)
            put(job/"prompt-A.txt",b"prompt")
            m={"profile":"parallel-socket-local-8-8","wave":1,"cases":[{"case":"A","sha256":digest(b"prompt")}]}
            put(job/"manifest.json",encode(m).encode())
            unit,props,argv=root.expected(key,d,lab)
            binding={"request":e["request"],"wave":w,"unit":unit,"properties":props,"argv":argv,"manifest":m}
            root.binding_ok(binding,key,unit,props,argv,e)
            root.verify_files(lab,os.getuid(),e,pins,binding)
            with self.assertRaises(ValueError):root.binding_ok({**binding,"argv":["sh"]},key,unit,props,argv,e)
            with self.assertRaises(ValueError):root.binding_ok({**binding,"properties":{**props,"User":"root"}},key,unit,props,argv,e)
            put(job/"prompt-A.txt",b"changed")
            with self.assertRaises(ValueError):root.verify_files(lab,os.getuid(),e,pins,binding)
            put(job/"prompt-A.txt",b"prompt")
            put(lab/"bin/wave.py",b"changed")
            with self.assertRaises(ValueError):root.verify_files(lab,os.getuid(),e,pins,binding)

    def test_main_movement_and_closed_issue_block(self):
        e=entry(97)
        class API:
            ref=lambda self,n:e["base_commit"]
            get=lambda self,r,p:{"number":97,"state":"open"}
        current_issue(e,API(),API())
        with self.assertRaises(ValueError):current_issue({**e,"base_commit":"b"*40},API(),API())
        class Closed(API):
            get=lambda self,r,p:{"number":97,"state":"closed"}
        with self.assertRaises(ValueError):current_issue(e,Closed(),API())

    def test_client_scoped_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab=Path(tmp);e=entry(97);key="a"*64
            (lab/"controller"/key).mkdir(parents=True)
            sent=[];run=broker_run(lab,request=e["request"],invoke=sent.append)
            run(["sudo","-n","systemd-run",str(lab/"jobs"/key)])
            run(["sudo","-n","systemctl","stop","ibis-development-"+key[:32]+".service"])
            self.assertEqual(sent,[{"action":"launch","key":key,"request":e["request"]},
                                   {"action":"stop","key":key,"request":e["request"]}])
            with self.assertRaises(RuntimeError):run(["sudo","-n","systemctl","stop","docker.service"])
