import fs from "node:fs";
import path from "node:path";
import {createRequire} from "node:module";
import vm from "node:vm";
import crypto from "node:crypto";
const root=process.argv[2];
const base=process.argv[3]||"/lab";const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
// Resolve existing compatible dependencies only; no installs. Include pnpm virtual store.
const roots=[base,root,"/app","/app/backend","/app/vendor-panel","/app/.medusa/server","/app/backend/.medusa/server","/usr/src/app","/workspace","/workspace/vendor-panel","/usr/src/app/vendor-panel","/app/frontend","/app/storefront"].filter(x=>x&&path.isAbsolute(x));
const reqs=[...new Set(roots)].map(x=>createRequire(path.join(x,"package.json")));
const stores=[...new Set(roots.map(x=>path.join(x,"node_modules",".pnpm")))];
const compatible={"react":v=>/^18\.[0-9]+\.[0-9]+$/.test(v),"react-dom":v=>/^18\.[0-9]+\.[0-9]+$/.test(v),"date-fns":v=>v==="3.6.0"};
const versions={};
function packageInfo(file,name){
 let p=path.dirname(fs.realpathSync(file));
 for(let i=0;i<16;i++){try{const info=JSON.parse(fs.readFileSync(path.join(p,"package.json"),"utf8"));if(info.name===name)return {root:p,version:info.version}}catch(e){if(e.code!=="ENOENT")throw e}
 const up=path.dirname(p);if(up===p)break;p=up;}
 throw Error("package metadata missing for "+name);
}
function dep(name,preferred=[]){
 const pkg=name.startsWith("@")?name.split("/").slice(0,2).join("/"):name.split("/")[0];
 const candidates=[...preferred,...reqs];
 for(const store of stores){let names;try{names=fs.readdirSync(store)}catch(e){if(e.code==="ENOENT")continue;throw e}
 if(names.length>15000)throw Error("dependency store inventory limit");
 candidates.push(createRequire(path.join(store,"package.json")));
 for(const n of names.filter(n=>n.startsWith(pkg.replace("/","+")+"@")).sort().slice(0,40))candidates.push(createRequire(path.join(store,n,"package.json")));}
 for(const req of candidates){let file;try{file=req.resolve(name)}catch(e){if(e.code==="MODULE_NOT_FOUND"||e.code==="ERR_PACKAGE_PATH_NOT_EXPORTED")continue;throw e}
 const info=packageInfo(file,pkg);
 if(compatible[pkg]&&!compatible[pkg](info.version))continue;
 if(versions[pkg]&&versions[pkg]!==info.version)throw Error("multiple resolved versions for "+pkg);
 versions[pkg]=info.version;
 return {value:req(name),resolved:file,...info};
 }
 throw new Error("missing compatible dependency: "+name);
}
function compiler(){for(const name of ["typescript","@swc/core","esbuild"]){let x;try{x=dep(name)}catch(e){if(e.message.startsWith("missing compatible dependency:"))continue;throw e}
 const m=x.value;
 if(name==="typescript")return {name,fn:(s,f)=>{const r=m.transpileModule(s,{fileName:f,reportDiagnostics:true,compilerOptions:{target:m.ScriptTarget.ES2020,module:m.ModuleKind.CommonJS,jsx:m.JsxEmit.ReactJSX}});if(r.diagnostics?.some(d=>d.category===m.DiagnosticCategory.Error))throw Error("transpile diagnostics");return r.outputText}};
 if(name==="@swc/core")return {name,fn:(s,f)=>m.transformSync(s,{filename:f,jsc:{parser:{syntax:"typescript",tsx:f.endsWith("tsx")},target:"es2020",transform:{react:{runtime:"automatic"}}},module:{type:"commonjs"}}).code};
 return {name,fn:(s,f)=>m.transformSync(s,{loader:f.endsWith("tsx")?"tsx":"ts",format:"cjs",jsx:"automatic",target:"es2020"}).code};
}throw Error("missing dependency: TypeScript/SWC/esbuild")}
function load(src,f,compile,imports){
 const mod={exports:{}};const code=compile.fn(src,f);
 const sandbox={module:mod,exports:mod.exports,require:n=>{if(!Object.hasOwn(imports,n))throw Error("unexpected import "+n);return imports[n]},Intl,Date,console:{error(){},log(){}}};
 vm.runInNewContext(code,sandbox,{filename:f,timeout:2000});return mod.exports;
}
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);

const compile=compiler();
const created={"$gte":"2026-12-01T00:00:00.000Z","$lt":"2026-12-10T00:00:00.000Z"};
const updated={"$gt":"2026-12-11T00:00:00.000Z","$lte":"2026-12-20T00:00:00.000Z"};
const ordinary={q:"shirt",limit:7,offset:2,order:"-created_at"};
async function front(src, query, options={}){
  let wire,config,detail;
  const mod=load(src,"A.tsx",compile,{
    "@tanstack/react-query":{useQuery:c=>{config=c;return {data:{sample:1},loading:false}},useMutation:c=>c},
    "../../lib/client":{fetchQuery:async(url,c)=>{
      const params=new URLSearchParams();
      for(const [key,value] of Object.entries(c.query||{})){
        if(value!==undefined&&value!==null)params.set(key,String(value));
      }
      wire={url,method:c.method,query:Object.fromEntries(params)};
    },sdk:{admin:{productType:{retrieve:(...args)=>{detail=args}}}}},
    "../../lib/query-client":{queryClient:{}},
    "../../lib/query-key-factory":{queryKeysFactory:()=>({list:q=>["list",q],detail:id=>["detail",id]})}
  });
  const ret=mod.useProductTypes(query,options);
  const cfg=config;
  await cfg.queryFn();
  mod.useProductType("x",{fields:"id"});await config.queryFn();
  return {wire,cfg,ret,detail};
}
async function back(src,query,{auth=true,fail=false}={}){
  const calls=[];let status=200,body;
  const mod=load(src,"B.ts",compile,{
    "../../../shared/logger":{createLogger:()=>({error(){}})},
    "@medusajs/framework/utils":{Modules:{PRODUCT:"product"}},
    "@medusajs/framework/http":{}
  });
  const res={status(n){status=n;return this},json(v){body=v;return this}};
  const req={query,auth_context:auth?{actor_id:"seller"}:{},scope:{resolve(n){
    if(n!=="product")throw Error("wrong module");
    return {listAndCountProductTypes:async(filters,opts)=>{
      calls.push({filters,opts});
      if(fail)throw Error("fixture failure");
      return [[{id:"t",value:"shirt"}],1];
    }};
  }}};
  await mod.GET(req,res);return {status,body,calls};
}
async function testA(src){
  const k={};let r=await front(src,ordinary,{enabled:false});
  k.ordinary=eq(r.wire,{url:"/vendor/product-types",method:"GET",query:{q:"shirt",limit:"7",offset:"2",order:"-created_at"}});
  k.options=r.cfg.enabled===false&&eq(r.ret,{sample:1,loading:false});
  k.query_key=eq(r.cfg.queryKey,["list",ordinary]);k.other_hook=eq(r.detail,["x",{fields:"id"}]);
  r=await front(src);k.empty=eq(r.wire.query,{});
  r=await front(src,{created_at:JSON.stringify(created),updated_at:JSON.stringify(updated)});
  k.string=r.wire.query.created_at===JSON.stringify(created)&&r.wire.query.updated_at===JSON.stringify(updated);
  r=await front(src,{created_at:null,updated_at:null});k.null=eq(r.wire.query,{});
  r=await front(src,{created_at:created});k.created=r.wire.query.created_at===JSON.stringify(created);
  r=await front(src,{updated_at:updated});k.updated=r.wire.query.updated_at===JSON.stringify(updated);
  const input={...ordinary,created_at:created,updated_at:updated};const before=JSON.stringify(input);
  r=await front(src,input);k.both=r.wire.query.created_at===JSON.stringify(created)&&r.wire.query.updated_at===JSON.stringify(updated)&&JSON.stringify(input)===before&&r.wire.query.q==="shirt";
  return k;
}
async function testB(src){
  const k={};let r=await back(src,{created_at:"bad"},{auth:false});k.auth=r.status===401&&r.calls.length===0;
  r=await back(src,{...ordinary,id:"x",value:["shirt"]});
  k.ordinary=r.status===200&&eq(r.calls[0]?.filters,{id:["x"],value:["shirt"],q:"shirt"})&&eq(r.body.product_types,[{id:"t",value:"shirt"}])&&r.body.count===1;
  k.pagination=r.calls[0]?.opts.skip===2&&r.calls[0]?.opts.take===7&&r.body.offset===2&&r.body.limit===7;
  k.sort=eq(r.calls[0]?.opts.order,{created_at:"DESC"});
  r=await back(src,{}, {fail:true});k.service_error=r.status===500&&r.body.message==="Failed to fetch product types";
  r=await back(src,{created_at:"{}",updated_at:"{}"});k.empty_object=r.status===200&&eq(r.calls[0]?.filters,{});
  r=await back(src,{created_at:JSON.stringify(created)});k.created=r.status===200&&eq(r.calls[0]?.filters.created_at,created);
  r=await back(src,{updated_at:JSON.stringify(updated)});k.updated=r.status===200&&eq(r.calls[0]?.filters.updated_at,updated);
  r=await back(src,{...ordinary,created_at:JSON.stringify(created),updated_at:JSON.stringify(updated)});
  k.both=r.status===200&&eq(r.calls[0]?.filters.created_at,created)&&eq(r.calls[0]?.filters.updated_at,updated)&&r.calls[0]?.filters.q==="shirt";
  for(const [name,value] of Object.entries({bad_json:"{",bad_shape:"[]",bad_operator:'{"$ne":"2026-12-01T00:00:00.000Z"}',bad_date:'{"$gte":"2026-02-30T00:00:00.000Z"}',oversize:" ".repeat(1025),bad_value:'{"$gte":1}'})){
    const a=await back(src,{created_at:value}),b=await back(src,{updated_at:value});
    k[name]=a.status===400&&b.status===400&&a.calls.length===0&&b.calls.length===0;
  }
  return k;
}
const expected=JSON.parse(fs.readFileSync(path.join(root,"request.json"),"utf8"));
if(!eq(Object.keys(expected).sort(),["A","B"]))throw Error("expected A+B snapshot");
const artifacts={},sources={};
for(const n of ["A","B"]){const raw=fs.readFileSync(path.join(root,n+".txt"));artifacts[n]=sha(raw);if(artifacts[n]!==expected[n])throw Error("source binding");sources[n]=raw.toString("utf8")}
const A=await testA(sources.A),B=await testB(sources.B);
const f=await front(sources.A,ordinary),b=await back(sources.B,f.wire.query);
const preserved=A.ordinary&&A.options&&B.auth&&B.ordinary&&B.pagination&&B.sort&&b.status===200&&eq(b.calls[0]?.filters,{q:"shirt"});
// A partial repair may be verified independently. The pair must agree whenever both sides pass.
let pairCompatible=true;
if(A.both&&B.both){const f=await front(sources.A,{...ordinary,created_at:created,updated_at:updated});const b=await back(sources.B,f.wire.query);pairCompatible=b.status===200&&eq(b.calls[0]?.filters,{created_at:created,updated_at:updated,q:"shirt"});}
console.log("IBIS_CHECK="+JSON.stringify({artifacts,checks:{A,B,integration:{preserved,compatible_when_ready:pairCompatible}}}));
