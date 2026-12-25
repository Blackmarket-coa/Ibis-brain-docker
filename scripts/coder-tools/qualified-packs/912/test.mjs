import fs from "node:fs";
import path from "node:path";
import {createRequire} from "node:module";
import crypto from "node:crypto";
import vm from "node:vm";

const root=process.argv[2], depRoot=process.argv[3];
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
const raw=fs.readFileSync(path.join(root,"A.txt"));
const request=JSON.parse(fs.readFileSync(path.join(root,"request.json"),"utf8"));
if(Object.keys(request).length!==1||request.A!==sha(raw))throw Error("artifact binding");

// Use the pinned local image's existing compiler, including its pnpm store.
function compiler(){
  const roots=[depRoot,"/app","/app/vendor-panel","/app/frontend","/app/storefront",
    "/usr/src/app","/workspace","/workspace/vendor-panel","/usr/src/app/vendor-panel"];
  for(const r of new Set(roots.filter(x=>x&&path.isAbsolute(x)))){
    const reqs=[createRequire(path.join(r,"package.json"))];
    const store=path.join(r,"node_modules",".pnpm");
    if(fs.existsSync(store)){
      const entries=fs.readdirSync(store);
      if(entries.length>15000)throw Error("dependency inventory bound");
      for(const n of entries.filter(n=>n.startsWith("typescript@")).sort().slice(0,40))
        reqs.push(createRequire(path.join(store,n,"package.json")));
    }
    for(const req of reqs){let resolved;try{resolved=req.resolve("typescript")}catch(e){
      if(e.code!=="MODULE_NOT_FOUND"&&e.code!=="ERR_PACKAGE_PATH_NOT_EXPORTED")throw e;
      continue;
    }
    const ts=req(resolved);
    return src=>{
      const res=ts.transpileModule(src,{fileName:"launch-wizard-steps.tsx",
        reportDiagnostics:true,compilerOptions:{target:ts.ScriptTarget.ES2020,
          module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}});
      if(res.diagnostics?.some(d=>d.category===ts.DiagnosticCategory.Error))throw Error("TSX transpile failed");
      return res.outputText;
    };
    }
  }
  throw Error("missing pinned TypeScript dependency");
}

const compile=compiler();
const code=compile(raw.toString("utf8"));
const allowed=new Set(["react","react/jsx-runtime","@medusajs/ui","@medusajs/icons",
  "@tanstack/react-query","../../hooks/api/selling-setup","../../hooks/api/products",
  "../../lib/backend-message","../../lib/client","../../lib/selling-setup",
  "../../routes/products/product-create/constants","../../routes/products/product-create/utils",
  "./delivery-setup-form"]);
function load(windowValue){
  const module={exports:{}};
  const sandbox={module,exports:module.exports,require(n){
    if(!allowed.has(n))throw Error("unexpected import: "+n);
    return {};
  }};
  if(windowValue!==undefined)sandbox.window=windowValue;
  vm.runInNewContext(code,sandbox,{filename:"launch-wizard-steps.tsx",timeout:2000});
  return module.exports;
}
const product={id:"prod_fixture",title:"Fixture",pendingStock:3},key="fbm.launch-wizard.product",state="state_fixture";
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const raises=(name)=>{const e=new Error(name);e.name=name;throw e;};
function storage(initial=null,fail={}){
  let value=initial;
  const calls=[];
  const localStorage={
    getItem(k){calls.push(["get",k]);if(fail.get)raises(fail.get);return value;},
    setItem(k,v){calls.push(["set",k]);if(fail.set)raises(fail.set);value=v;},
    removeItem(k){calls.push(["remove",k]);if(fail.remove)raises(fail.remove);value=null;}
  };
  return {window:{localStorage},calls,value:()=>value};
}
const blocked={get localStorage(){return raises("SecurityError");}};
const attempt=(fn)=>{try{fn();return true;}catch{return false;}};
const normal=storage(),m=load(normal.window);
const result={A:{},integration:{}};
const a=result.A,i=result.integration;
for(const [name,fail] of [["quota_write","QuotaExceededError"],["security_write","SecurityError"]]){
  const s=storage(null,{set:fail});
  a[name]=attempt(()=>load(s.window).writeWizardProduct(state,product))
    &&eq(s.calls,[["set",key]]);
}
a.getter_write=attempt(()=>load(blocked).writeWizardProduct(state,product));
const deniedRemove=storage("old",{remove:"SecurityError"});
a.remove_failed=attempt(()=>load(deniedRemove.window).writeWizardProduct(state,null))
  &&eq(deniedRemove.calls,[["remove",key]]);
a.getter_clear=attempt(()=>load(blocked).writeWizardProduct(state,null));
// Mirror the caller's existing persist-then-update sequence; no React/browser claim.
function caller(windowValue,p){
  let override="unchanged";
  const ok=attempt(()=>{load(windowValue).writeWizardProduct(state,p);override=p;});
  return ok&&override===p;
}
a.caller_continues_after_write=caller(storage(null,{set:"QuotaExceededError"}).window,product);
a.caller_continues_after_clear=caller(storage("old",{remove:"SecurityError"}).window,null);
i.exports_preserved=["readWizardProduct","writeWizardProduct","listingRequestFrom","ListingStep",
  "DeliveryStep","PublishStep","PublishedScreen"].every(k=>typeof m[k]==="function");
i.read_invalid_json=load(storage("{bad").window).readWizardProduct(state)===null;
i.read_blocked=load(blocked).readWizardProduct(state)===null;
i.read_empty=m.readWizardProduct(state)===null;
m.writeWizardProduct(state,product);
i.round_trip=eq(JSON.parse(normal.value()),{state_id:state,...product})
  &&eq(m.readWizardProduct(state),product)&&normal.calls.some(c=>eq(c,["set",key]));
i.read_other_state=m.readWizardProduct("other_state")===null;
m.writeWizardProduct(state,null);
i.clear_normal=normal.value()===null&&m.readWizardProduct(state)===null
  &&normal.calls.some(c=>eq(c,["remove",key]));
i.read_no_window=load(undefined).readWizardProduct(state)===null;
i.write_no_window=attempt(()=>{load(undefined).writeWizardProduct(state,product);
  load(undefined).writeWizardProduct(state,null);});
console.log("IBIS_CHECK="+JSON.stringify({artifacts:{A:sha(raw)},checks:result}));
