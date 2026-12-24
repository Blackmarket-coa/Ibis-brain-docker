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
const jsx=(type,props,key)=>({type,props:props||{},key});
const Fragment="fragment";
function collect(x,type,out=[]){
 if(Array.isArray(x)){for(const item of x)collect(item,type,out);return out}
 if(!x||typeof x!=="object")return out;
 if(x.type===type)out.push(x);
 if(x.props)collect(x.props.children,type,out);
 return out;
}
function textOf(x){
 if(Array.isArray(x))return x.map(textOf).join("");
 if(x&&typeof x==="object")return textOf(x.props?.children);
 return typeof x==="string"||typeof x==="number"?String(x):"";
}
const fixture=[
 {id:"o1", order_set:{id:"set1",display_id:7,created_at:"2026-01-01"},total:5,currency_code:"usd",reviews:[]},
 {id:"o2", order_set:{id:"set1",display_id:7,created_at:"2026-01-01"},total:8,currency_code:"usd",reviews:[{id:"r1"}]}
];
const lookupError=Error("customer lookup failure");
const compile=compiler();
async function run(c,src,o={}){
 const calls=[];let value,error;
 const context=o.context??{customer:{id:"customer"},isAuthenticated:true};
 const m={AccountLoadingState:"AccountLoadingState",LoginForm:"LoginForm",ParcelAccordion:"ParcelAccordion",UserNavigation:"UserNavigation"};
 const imports={
   "react/jsx-runtime":{jsx,jsxs:jsx,Fragment},
   "@/components/molecules":m,
   "@/components/sections":{OrdersPagination:"OrdersPagination"},
   "@/components/organisms":{ReviewsToWrite:"ReviewsToWrite"},
   "@/lib/data/customer":{retrieveCustomerContext:async()=>{calls.push("customer");if(o.lookupFail)throw lookupError;return context}},
   "@/lib/data/orders":{listOrders:async()=>{calls.push("orders");if(Object.hasOwn(o,"failure"))throw o.failure;return o.empty?[]:fixture}},
   "lodash":{isEmpty:x=>Array.isArray(x)&&x.length===0},
 };
 const mod=load(src,c+".tsx",compile,imports);
 try{value=await mod.default({searchParams:Promise.resolve({page:"1"})})}catch(e){error=e}
 return {value,error,calls,metadata:mod.metadata};
}
const good=["signed_out","auth_pending","auth_error","success","empty","metadata","navigation"];
const transient={network:Error("private backend detail"),rate:{status:429},server:{status:500},edge:{status:599},statusCode:{statusCode:503},response:{response:{status:502}},cause:{cause:{status:504}}};
const refused={unauthorized:{status:401},forbidden:{status:403},bad:{status:400},missing:{status:404},outside:{status:600},priority:{status:403,response:{status:503}},invalid:{status:"503"}};
async function test(c,src){
 const title=c==="A"?"Orders":"Reviews",description=`We couldn't load your ${title.toLowerCase()}. Please try again in a moment.`;
 const k={};
 let r=await run(c,src,{context:{customer:null,isAuthenticated:false}});
 k.signed_out=!r.error&&r.value?.type==="LoginForm"&&eq(r.calls,["customer"]);
 r=await run(c,src,{context:{customer:null,isAuthenticated:true}});
 k.auth_pending=!r.error&&r.value?.type==="AccountLoadingState"&&r.value.props.title===title&&!r.value.props.description&&eq(r.calls,["customer"]);
 r=await run(c,src,{lookupFail:true});k.auth_error=r.error===lookupError&&eq(r.calls,["customer"]);
 r=await run(c,src);
 const parcels=collect(r.value,"ParcelAccordion"),reviews=collect(r.value,"ReviewsToWrite");
 k.success=!r.error&&eq(r.calls,["customer","orders"])&&(c==="A"?parcels.length===1&&parcels[0].props.orderId==="set1"&&parcels[0].props.total===13&&parcels[0].props.orderDisplayId==="#7"&&eq(parcels[0].props.orders,fixture):reviews.length===1&&eq(reviews[0].props.orders,[fixture[0]]));
 k.metadata=r.metadata?.title==="Your "+title;
 k.navigation=collect(r.value,"UserNavigation").length===1;
 r=await run(c,src,{empty:true});
 k.empty=!r.error&&eq(r.calls,["customer","orders"])&&(c==="A"?textOf(r.value).includes("No orders")&&collect(r.value,"ParcelAccordion").length===0:collect(r.value,"ReviewsToWrite").length===1&&eq(collect(r.value,"ReviewsToWrite")[0].props.orders,[]));
 for(const [n,failure] of Object.entries(transient)){
   r=await run(c,src,{failure});
   k["recover_"+n]=!r.error&&r.value?.type==="AccountLoadingState"&&r.value.props.title===title&&r.value.props.description===description&&eq(r.calls,["customer","orders"]);
 }
 for(const [n,failure] of Object.entries(refused)){
   r=await run(c,src,{failure});k["propagate_"+n]=r.error===failure&&eq(r.calls,["customer","orders"]);
 }
 return k;
}
const expected=JSON.parse(fs.readFileSync(path.join(root,"request.json"),"utf8"));
if(!eq(Object.keys(expected).sort(),["A","B"]))throw Error("expected A/B snapshot");
const artifacts={},checks={};
for(const c of ["A","B"]){
 const raw=fs.readFileSync(path.join(root,c+".txt"));
 artifacts[c]=sha(raw);if(artifacts[c]!==expected[c])throw Error("source binding");
 checks[c]=await test(c,raw.toString("utf8"));
}
checks.integration={auth_and_success:["A","B"].every(c=>good.every(n=>checks[c][n]===true))};
console.log("IBIS_CHECK="+JSON.stringify({artifacts,checks}));
