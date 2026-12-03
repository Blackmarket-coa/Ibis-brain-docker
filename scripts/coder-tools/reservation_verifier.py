"""Independent host assertions. This file is never mounted into candidate containers."""
import json
import random
import secrets
import select
import os
import time

MARKER=b"BMC_BENCH "


class Protocol:
    def __init__(self,process,guard=lambda:None):
        self.process=process;self.guard=guard;self.buffer=b""
        if self.read(30)!={"ready":True}:raise ValueError("Candidate runtime did not initialize")

    def read(self,timeout):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            self.guard()
            if b"\n" in self.buffer:
                line,self.buffer=self.buffer.split(b"\n",1)
                if len(line)>200000:raise ValueError("Oversized runtime frame")
                if line.startswith(MARKER):return json.loads(line[len(MARKER):])
                continue
            if len(self.buffer)>200000:raise ValueError("Oversized runtime output")
            if select.select([self.process.stdout],[],[],0.5)[0]:
                data=os.read(self.process.stdout.fileno(),8192)
                if not data:raise ValueError("Candidate runtime exited")
                self.buffer+=data
        raise TimeoutError("Candidate operation exceeded its deadline")

    def call(self,op,expect_error=False,**params):
        identifier=secrets.token_hex(12)
        self.process.stdin.write((json.dumps({"id":identifier,"op":op,**params})+"\n").encode())
        self.process.stdin.flush()
        response=self.read(30)
        if not isinstance(response,dict) or response.get("id")!=identifier or type(response.get("ok")) is not bool:
            raise ValueError("Runtime protocol frame does not match this operation")
        if expect_error:
            if response["ok"] is not False:raise AssertionError("Invalid operation did not reject")
            return response.get("error")
        if response["ok"] is not True:
            raise AssertionError("Runtime protocol rejected the operation")
        return response.get("value")


class Verifier:
    def __init__(self,protocol,seed):
        self.p=protocol;self.rng=random.Random(seed);self.checks=0

    def check(self,condition,message):
        self.checks+=1
        if not condition:raise AssertionError(message)

    def reset(self,stock=20,mode="immediate"):
        self.p.call("reset",stock={"tea":stock,"coffee":stock},mode=mode)

    def start(self,job,args,kind="service"):
        self.p.call("start",job=job,args=args,kind=kind)

    def wait(self,*jobs):return self.p.call("wait",jobs=list(jobs))
    def stock(self,sku="tea"):return self.p.call("stock",sku=sku)
    def args(self,owner="owner",request="request",quantity=2,sku="tea"):
        return {"owner":owner,"requestId":request,"quantity":quantity,"sku":sku}

    def receipt(self,result,args):
        self.check(result.get("ok") is True,"Reservation rejected")
        value=result.get("value")
        self.check(isinstance(value,dict) and set(value)==set(args),"Receipt fields changed")
        self.check(value==args and type(value["quantity"]) is int,"Receipt data differs")
        self.check(result.get("frozen") is True,"Receipt is not frozen")

    def keys(self):
        self.reset()
        pairs=[("a:b","c"),("a","b:c"),("owner","request"),(" owner ","request"),("é🚀","x:y")]
        keys=[self.p.call("key",owner=a,requestId=b) for a,b in pairs]
        self.check(len(set(keys))==len(pairs),"Identity tuples collide")
        for (a,b),key in zip(pairs,keys):
            self.check(self.p.call("key",owner=a,requestId=b)==key,"Request key is unstable")
        for owner,request in (("","id"),(0,"id"),("owner",None),("owner",[]),("owner","")):
            self.p.call("key",expect_error=True,owner=owner,requestId=request)
            self.check(True,"Invalid identity must reject")

    def invalid_quantities(self):
        for n,quantity in enumerate((0,-1,1.25,"2",None,True,9007199254740992)):
            self.reset(10)
            self.start(str(n),{"sku":"tea","quantity":quantity},"inventory")
            self.check(self.wait(str(n))[0].get("ok") is False,"Invalid quantity accepted")
            self.check(self.stock()==10 and self.p.call("calls")==0,"Invalid quantity mutated inventory")
        for n,sku in enumerate(("",0,None)):
            self.reset(10);self.start(str(n),{"sku":sku,"quantity":1},"inventory")
            self.check(self.wait(str(n))[0].get("ok") is False,"Invalid inventory SKU accepted")
            self.check(self.p.call("calls")==0 and self.stock()==10,"Invalid SKU reached the hook")

    def conservation(self):
        stock=self.rng.randint(3,12);attempts=stock+self.rng.randint(5,15)
        self.reset(stock,"barrier")
        for n in range(attempts):self.start(str(n),{"sku":"tea","quantity":1},"inventory")
        self.p.call("release")
        results=self.wait(*(str(n) for n in range(attempts)))
        accepted=sum(r.get("ok") is True for r in results)
        self.check(accepted==stock,"Concurrent inventory over/under-allocation")
        self.check(self.stock()==0 and self.p.call("calls")==stock,"Stock conservation failed")

    def duplicate_concurrency(self):
        self.reset(100,"barrier");args=self.args(quantity=3)
        ids=[str(n) for n in range(24)]
        for job in ids:self.start(job,args)
        self.p.call("release")
        for result in self.wait(*ids):self.receipt(result,args)
        self.check(self.stock()==97 and self.p.call("calls")==1,"Duplicate request consumed inventory")
        self.check(self.p.call("same",jobs=ids) is True,"Pending duplicates did not share a receipt")
        self.start("later",args);self.receipt(self.wait("later")[0],args)
        self.check(self.p.call("same",jobs=[ids[0],"later"]) is True,"Successful retry changed receipt identity")

    def conflicting_payloads(self):
        self.reset(10,"barrier");first=self.args(quantity=2)
        self.start("a",first);self.start("b",self.args(quantity=3));self.start("c",self.args(quantity=2,sku="coffee"))
        self.p.call("release");results=self.wait("a","b","c")
        self.receipt(results[0],first)
        self.check(all(r.get("ok") is False for r in results[1:]),"Pending conflicting payload accepted")
        self.start("later",self.args(quantity=4))
        self.check(self.wait("later")[0].get("ok") is False,"Completed conflicting payload accepted")
        self.check(self.stock()==8 and self.stock("coffee")==10 and self.p.call("calls")==1,"Conflict consumed inventory")

    def owner_isolation(self):
        self.reset(20)
        inputs=[self.args("a:b","c",2),self.args("a","b:c",3),self.args("__proto__","same",1),self.args("other","same",2)]
        for n,args in enumerate(inputs):self.start(str(n),args);self.receipt(self.wait(str(n))[0],args)
        self.check(self.stock()==12 and self.p.call("calls")==4,"Owner/request identity collision")

    def transient_retry(self):
        self.reset(5,"fail_once");args=self.args()
        self.start("fail",args)
        self.check(self.wait("fail")[0].get("ok") is False,"Injected hook failure was swallowed")
        self.check(self.stock()==5,"Failure consumed stock")
        self.start("retry",args);self.receipt(self.wait("retry")[0],args)
        self.check(self.stock()==3 and self.p.call("calls")==2,"Failed request was not retryable")

    def rollback_interleaving(self):
        self.reset(8,"barrier_fail_first")
        self.start("failure",{"sku":"tea","quantity":2},"inventory")
        self.start("success",{"sku":"tea","quantity":3},"inventory")
        self.p.call("release");results=self.wait("failure","success")
        self.check(results[0].get("ok") is False and results[1].get("ok") is True,"Interleaved hook result changed")
        self.check(self.stock()==5,"Rollback lost stock or undid another success")

    def validation_and_bounds(self):
        for n,args in enumerate((self.args(owner=""),self.args(owner=0),self.args(request=[]),self.args(request=""),self.args(sku=""))):
            self.reset(10);self.start(str(n),args)
            self.check(self.wait(str(n))[0].get("ok") is False,"Invalid request identity/SKU accepted")
            self.check(self.stock()==10 and self.p.call("calls")==0,"Invalid service request reached inventory")
        self.reset(9007199254740991);args=self.args(owner=" ",request=" é:",quantity=9007199254740991)
        self.start("max",args);self.receipt(self.wait("max")[0],args)
        self.check(self.stock()==0,"Safe-integer quantity failed")
        self.reset(10)
        self.check(self.stock("unknown")==0,"Unknown SKU has nonzero stock")
        for n,kind in enumerate(("inventory","service")):
            self.start(str(n),self.args(sku="unknown",quantity=1),kind)
            self.check(self.wait(str(n))[0].get("ok") is False,"Unknown SKU was allocated")
        self.check(self.p.call("calls")==0 and self.stock()==10,"Unknown SKU reached hook or mutated stock")

    def sequential_properties(self):
        self.reset(80);stock=80;cache={}
        for n in range(120):
            owner=self.rng.choice(("a:b","a","é🚀","owner"));request=self.rng.choice(("c","b:c","r1","r2"," "))
            quantity=self.rng.randint(1,4);args=self.args(owner,request,quantity)
            key=(owner,request);prior=cache.get(key)
            expected=prior==quantity if prior is not None else stock>=quantity
            self.start(str(n),args);result=self.wait(str(n))[0]
            self.check(result.get("ok") is expected,"Seeded idempotency/property result differs")
            if expected:
                self.receipt(result,args)
                if prior is None:stock-=quantity;cache[key]=quantity
            current=self.stock()
            self.check(type(current) is int and current==stock,"Seeded stock invariant differs")

    def run(self):
        groups=[]
        for name in ("keys","invalid_quantities","conservation","duplicate_concurrency","conflicting_payloads",
                     "owner_isolation","transient_retry","rollback_interleaving","validation_and_bounds","sequential_properties"):
            try:
                getattr(self,name)()
                groups.append({"name":name,"passed":True})
            except AssertionError as error:
                groups.append({"name":name,"passed":False,"error":str(error)[:250]})
        return {"passed":all(g["passed"] for g in groups),"groups":groups,"assertions":self.checks}
