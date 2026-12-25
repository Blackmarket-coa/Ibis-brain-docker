"""No privileged calls or network: recipe admission and broker boundary controls."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

import run_qualified_development as recipe
from development_agent.scheduler import digest,encode
from qualified_wave import broker_run

spec=importlib.util.spec_from_file_location("root_broker",Path(__file__).with_name("qualified-wave-root.py"))
root=importlib.util.module_from_spec(spec);spec.loader.exec_module(root)

class QualifiedDevelopmentTests(unittest.TestCase):
    def test_exact_two_file_pack(self):
        here=Path(__file__).parent
        raw={n:(here/"fixtures/product-types"/(n+".txt")).read_bytes() for n in "AB"}
        p=recipe.pack_for(raw,(here/"product_types_test.mjs").read_bytes())
        self.assertEqual(p["capacity"],2)
        self.assertEqual(p["request"],root.REQUEST)
        self.assertEqual({t["path"] for t in p["tasks"]},set(recipe.PATHS.values()))
        with self.assertRaises(ValueError):
            recipe.pack_for({**raw,"A":raw["A"]+b"\n"},b"test")
        r={"baseline":{"checks":{n:{**dict.fromkeys(recipe.GOOD[n],True),**dict.fromkeys(recipe.RED[n],False)} for n in "AB"}},
           "reference":{"checks":{n:dict.fromkeys(recipe.GOOD[n]+recipe.RED[n],True) for n in "AB"}}}
        recipe.check_preflight(r)
        r["baseline"]["checks"]["B"]["auth"]=False
        with self.assertRaises(ValueError): recipe.check_preflight(r)

    def test_broker_request_limit(self):
        key="a"*64
        self.assertEqual(root.request_value(b'{"action":"probe"}'),{"action":"probe"})
        self.assertEqual(root.request_value(encode({"action":"launch","key":key}).encode())["key"],key)
        for value in ({"action":"shell","key":key},{"action":"launch","key":"../root"},
                      {"action":"stop","key":key,"argv":["sh"]},{"action":"probe","user":"root"}):
            with self.assertRaises(ValueError): root.request_value(encode(value).encode())
        with self.assertRaises(ValueError): root.request_value(b'{"action":"probe","action":"probe"}')

    def test_exact_wave_and_properties(self):
        wave={"id":1,"claimed":True,"tasks":["A","B"],"bindings":{n:{"attempt":1,"lease":n.lower()*64} for n in "AB"}}
        key=root.wave_key(root.REQUEST,wave)
        self.assertEqual(key,digest(encode({"request":root.REQUEST,"wave":wave}).encode()))
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);lab=base/"model-lab-development-bb-fbm270";lab.mkdir()
            for p in (base/"fbm-coder-19",base/"owner-task-dispatch",lab/"jobs",lab/"controller",lab/"bin"):
                p.mkdir()
            (lab/"jobs"/key).mkdir()
            unit,props,argv=root.expected(key,base,lab)
            b={"request":root.REQUEST,"wave":wave,"unit":unit,"properties":props,"argv":argv,
               "manifest":{"profile":"parallel-socket-local-8-8","wave":1,
                           "cases":[{"case":n,"sha256":"a"*64} for n in "AB"]}}
            root.binding_ok(b,key,unit,props,argv)
            for change in ({"argv":["/bin/sh"]},{"properties":{**props,"User":"root"}},
                           {"unit":"docker.service"},{"request":"other"}):
                with self.assertRaises(ValueError): root.binding_ok({**b,**change},key,unit,props,argv)
            with self.assertRaises(ValueError): root.wave_key(root.REQUEST,{**wave,"id":3})
            with self.assertRaises(ValueError): root.wave_key(root.REQUEST,{**wave,"tasks":["A"]})
            status={"LoadState":"loaded","User":root.USER,"Transient":"yes","Description":props["Description"],
                    "ExecStart":"argv[]="+" ".join(argv)+" ;","InvocationID":"a"*32}
            self.assertEqual(root.owned(status,unit,props,argv),"a"*32)
            with self.assertRaises(ValueError): root.owned({**status,"User":"root"},unit,props,argv)

    def test_client_never_forwards_privileged_argv(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab=Path(tmp);(lab/"controller").mkdir(); key="a"*64
            (lab/"controller"/key).mkdir()
            requests=[]
            run=broker_run(lab,delegate=lambda a:a,invoke=lambda r:requests.append(r))
            run(["qualified-probe"])
            run(["sudo","-n","systemd-run","--property=User=root",str(lab/"jobs"/key)])
            run(["sudo","-n","systemctl","stop","ibis-development-"+key[:32]+".service"])
            self.assertEqual(requests,[{"action":"probe"},{"action":"launch","key":key},{"action":"stop","key":key}])
            with self.assertRaises(RuntimeError): run(["sudo","-n","systemctl","stop","docker.service"])
            with self.assertRaises(RuntimeError): run(["sudo","-n","sh"])
            self.assertEqual(run(["systemctl","show","something"]),["systemctl","show","something"])
