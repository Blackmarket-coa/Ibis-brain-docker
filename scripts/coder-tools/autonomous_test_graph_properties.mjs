/* Read-only pinned source closure. The disposable networkless Docker container
   is the security boundary. VM code sees only its own realm, a closed CommonJS
   graph, and a bounded native SHA-256 string/hex adapter, not Node's loader. */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import vm from "node:vm";
import {createRequire} from "node:module";
import {isDeepStrictEqual} from "node:util";
import {fileURLToPath} from "node:url";
const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
const ensure=(x,why)=>{if(!x)throw Error(why)};
const NATIVE="@native/sha256";
const nativeNames=new Set(["crypto","node:crypto"]);

function getTypescript(depRoot){
 for(const r of [depRoot,"/app","/app/vendor-panel","/app/frontend","/app/storefront","/usr/src/app","/workspace"].filter(Boolean)){
  const candidates=[r],store=path.join(r,"node_modules",".pnpm");
  if(fs.existsSync(store))for(const n of fs.readdirSync(store).filter(n=>n.startsWith("typescript@")).slice(0,20))candidates.push(path.join(store,n));
  for(const c of candidates){
   let ts;try{ts=createRequire(path.join(c,"package.json"))("typescript")}catch{continue}
   if(ts.version==="5.9.3")return ts;
  }
 }
 throw Error("pinned TypeScript 5.9.3 required");
}

export function compileGraph(ts,graph){
 const modules=Object.create(null),paths=Object.keys(graph.modules);
 ensure(graph.version===1&&paths.length>1&&paths.length<=24&&Object.hasOwn(graph.modules,graph.entry),"bounded graph");
 let bytes=0;
 for(const p of paths){
  const row=graph.modules[p],source=row.source;
  ensure(typeof source==="string"&&/^[A-Za-z0-9_./-]+\.(ts|js)$/.test(p),"graph source path");
  const size=Buffer.byteLength(source);bytes+=size;
  ensure(size>0&&size<=24000&&bytes<=64000,"graph source bytes");
  ensure(crypto.createHash("sha1").update("blob "+size+"\0").update(source).digest("hex")===row.blob,"graph source blob");
  const sf=ts.createSourceFile(p,source,ts.ScriptTarget.Latest,true);
  const specs=new Set();
  function walk(n){
   if(ts.isImportDeclaration(n)){
    ensure(n.importClause&&ts.isStringLiteral(n.moduleSpecifier)&&!n.attributes&&!n.assertClause,"unsupported static import");
    if(!n.importClause.isTypeOnly){
      specs.add(n.moduleSpecifier.text);
      if(nativeNames.has(n.moduleSpecifier.text)){
       const bindings=n.importClause.namedBindings;
       ensure(!n.importClause.name&&bindings&&ts.isNamedImports(bindings)&&
         bindings.elements.length>0&&bindings.elements.every(e=>!e.isTypeOnly&&(e.propertyName||e.name).text==="createHash"),
         "native import must be named createHash");
      }
    }
   }
   if(ts.isExportDeclaration(n)&&n.moduleSpecifier){
    ensure(ts.isStringLiteral(n.moduleSpecifier)&&!n.attributes&&!n.assertClause,"unsupported reexport");
    if(!n.isTypeOnly){ensure(!nativeNames.has(n.moduleSpecifier.text),"native reexport unsupported");specs.add(n.moduleSpecifier.text);}
   }
   ensure(!ts.isImportEqualsDeclaration(n)&&n.kind!==ts.SyntaxKind.ImportKeyword,"unsupported dynamic import");
   if(ts.isIdentifier(n))ensure(!n.text.startsWith("__ibis")&&!["require","eval","Function","process","globalThis","module","exports","WebAssembly","Buffer","__filename","__dirname"].includes(n.text),"unsupported runtime identifier");
   ts.forEachChild(n,walk);
  }
  walk(sf);
  ensure(isDeepStrictEqual([...specs].sort(),Object.keys(row.imports).sort()),"runtime AST/import manifest mismatch");
  for(const [name,target] of Object.entries(row.imports)){
   ensure(nativeNames.has(name)?target===NATIVE:
    (name.startsWith("./")||name.startsWith("../"))&&Object.hasOwn(graph.modules,target),"unsupported graph edge");
  }
  const compiled=ts.transpileModule(source,{fileName:p,reportDiagnostics:true,compilerOptions:{
    target:ts.ScriptTarget.ES2020,module:ts.ModuleKind.CommonJS}});
  ensure(!compiled.diagnostics?.some(d=>d.category===ts.DiagnosticCategory.Error),"graph transpile diagnostics");
  modules[p]={code:compiled.outputText,imports:row.imports};
 }
 return modules;
}

export function runGraph(modules,entry,spec){
 const graph=JSON.stringify(modules);
 // A host callback returns only a primitive; no host object, exception,
 // Buffer or prototype is passed into the VM. No general crypto interface.
 function realm(){
  let calls=0;
  const hash=text=>{
   try{
    if(typeof text!=="string"||Buffer.byteLength(text)>65536||++calls>128)return null;
    return crypto.createHash("sha256").update(text,"utf8").digest("hex");
   }catch{return null}
  };
  Object.setPrototypeOf(hash,null);Object.freeze(hash);
  const ctx=vm.createContext(Object.create(null),{codeGeneration:{strings:false,wasm:false},microtaskMode:"afterEvaluate"});
  ctx.__ibisNativeSha=hash;
  const bootstrap=`
    let __ibisFailed=false;
    const __ibisLoad=(()=>{
      const hash=this.__ibisNativeSha;delete this.__ibisNativeSha;
      const modules=JSON.parse(${JSON.stringify(graph)});
      const cache=Object.create(null),visiting=new Set();
      const fail=()=>{__ibisFailed=true;throw Error("unsupported graph operation")};
      const only=object=>new Proxy(Object.freeze(object),{get(target,key){if(!Object.hasOwn(target,key))return fail();return target[key]}});
      const native=only({createHash(algorithm){
        if(algorithm!=="sha256")return fail();
        let text="",closed=false,updated=false;
        const h=only({
          update(value,encoding="utf8"){
            if(closed||updated||typeof value!=="string"||!["utf8","utf-8"].includes(encoding)||text.length+value.length>65536)return fail();
            text=value;updated=true;return h;
          },
          digest(encoding){
            if(closed||encoding!=="hex")return fail();closed=true;
            const result=hash(text);if(typeof result!=="string")return fail();return result;
          }});
        return h;
      }});
      function load(name){
        if(!Object.hasOwn(modules,name)||visiting.has(name))return fail();
        if(Object.hasOwn(cache,name))return cache[name];
        const row=modules[name];visiting.add(name);
        const m={exports:{}};
        const require=(specifier)=>{
          if(typeof specifier!=="string"||!Object.hasOwn(row.imports,specifier))return fail();
          const target=row.imports[specifier];return target===${JSON.stringify(NATIVE)}?native:load(target);
        };
        // Factories are statically embedded by trusted harness, not eval.
        if(!Object.hasOwn(__ibisFactories,name))return fail();
        __ibisFactories[name](m,m.exports,require);
        visiting.delete(name);cache[name]=m.exports;return m.exports;
      }
      return load;
    })();
    const __ibisExports=__ibisLoad(${JSON.stringify(entry)});
  `;
  const factories="const __ibisFactories=Object.assign(Object.create(null),{"+
    Object.entries(modules).map(([p,r])=>JSON.stringify(p)+":function(module,exports,require){\n"+r.code+"\n}").join(",")+"});\n";
  vm.runInContext(factories+bootstrap,ctx,{timeout:2000});
  ensure(!vm.runInContext("__ibisFailed",ctx,{timeout:2000}),"unsupported graph initialization");
  return ctx;
 }
 function surface(ctx){
  return JSON.parse(vm.runInContext("JSON.stringify(Object.keys(__ibisExports).sort())",ctx,{timeout:2000}));
 }
 if(spec.preflight===true)return {surface:surface(realm()),checks:{}};
 let exported=null;const checks=Object.create(null),returns=new Map();
 let repeats=0;
 function invoke(row){
  ensure(!Object.keys(row.mocks||{}).length&&!Object.keys(row.globals||{}).length&&row.kind==="preserve"&&!Object.hasOwn(row,"new_export"),"graph cases must be unmocked preservation");
  const ctx=realm(),current=surface(ctx);
  if(exported===null)exported=current;else ensure(isDeepStrictEqual(exported,current),"unstable graph exports");
  ensure(current.includes(row.export),"existing graph export required");
  const script=`let __ibisResult=null;
    (async()=>{
      const fn=__ibisExports[${JSON.stringify(row.export)}];
      if(typeof fn!=="function"){__ibisResult=JSON.stringify({unsupported:true});return;}
      try{
        const value=await fn(...JSON.parse(${JSON.stringify(JSON.stringify(row.args))}));
        if(value===undefined){__ibisResult=JSON.stringify({undefined:true});return}
        try{const s=JSON.stringify({return:value});
          if(!Object.hasOwn(JSON.parse(s),"return"))throw Error("unsupported");
          __ibisResult=s;
        }catch{__ibisResult=JSON.stringify({unsupported:true})}
      }catch(e){__ibisResult=JSON.stringify({throws:e?.name||"unknown"})}
    })()`;
  vm.runInContext(script,ctx,{timeout:2000});
  ensure(!vm.runInContext("__ibisFailed",ctx,{timeout:2000}),"unsupported graph operation");
  const result=vm.runInContext("__ibisResult",ctx,{timeout:2000});
  ensure(typeof result==="string"&&result.length<=65536,"bounded settled graph result");
  const observed=JSON.parse(result);ensure(!observed.unsupported,"JSON-compatible graph function");
  return observed;
 }
 for(const row of spec.cases){
  const observed=invoke(row);
  const projection=expected=>{
   ensure(expected&&Object.keys(expected).sort().join(",")==="at,equals"&&Array.isArray(expected.at)
     &&expected.at.length>=1&&expected.at.length<=12&&expected.at.every(k=>
       (typeof k==="string"&&k.length>=1&&k.length<=100&&!["__proto__","constructor","prototype"].includes(k))
       ||(Number.isInteger(k)&&k>=0&&k<=1000)),"bounded graph property projection");
   let v=observed.return,found=Object.hasOwn(observed,"return");
   for(const k of expected.at){
    if(!found||v===null||typeof v!=="object"||!Object.hasOwn(v,k)){found=false;break}
    v=v[k];
   }
   return found&&isDeepStrictEqual(v,expected.equals);
  };
  if(Object.hasOwn(row.expected,"all")){
   const group=row.expected.all;
   ensure(Object.keys(row.expected).length===1&&Array.isArray(group)&&group.length>=2&&group.length<=4,
     "bounded grouped graph assertions");
   const paths=new Set();
   const outcomes=group.map(expected=>{
    const passed=projection(expected),key=JSON.stringify(expected.at.map(String));
    ensure(!paths.has(key),"duplicate grouped graph property projection");paths.add(key);
    return passed;
   });
   // One case, one execution, every assertion must hold.
   checks[row.id]=outcomes.every(Boolean);
  }else if(Object.hasOwn(row.expected,"repeat_equal")){
   ensure(Object.keys(row.expected).length===1&&row.expected.repeat_equal===true&&++repeats<=2,"bounded repeat equality");
   const again=invoke(row);
   checks[row.id]=Object.hasOwn(observed,"return")&&Object.hasOwn(again,"return")
     &&isDeepStrictEqual(observed.return,again.return);
  }else if(Object.hasOwn(row.expected,"sha256_hex")){
   ensure(Object.keys(row.expected).length===1&&row.expected.sha256_hex===true,"hex shape contract");
   checks[row.id]=typeof observed.return==="string"&&/^[0-9a-f]{64}$/.test(observed.return);
  }else if(Object.hasOwn(row.expected,"relation")){
   const r=row.expected.relation;
   ensure(Object.keys(row.expected).length===1&&r&&Object.keys(r).sort().join(",")==="case,kind"
     &&["equal","different"].includes(r.kind)&&returns.has(r.case),"prior relation reference");
   const prev=returns.get(r.case);
   ensure(prev.export===row.export,"same-export relation reference");
   checks[row.id]=Object.hasOwn(prev.observed,"return")&&Object.hasOwn(observed,"return")
     &&(isDeepStrictEqual(prev.observed.return,observed.return)===(r.kind==="equal"));
  }else if(Object.hasOwn(row.expected,"at"))checks[row.id]=projection(row.expected);
  else checks[row.id]=isDeepStrictEqual(observed,row.expected);
  returns.set(row.id,{export:row.export,observed});
 }
 return {surface:exported,checks};
}

function main(){
 const root=process.argv[2],depRoot=process.argv[3];
 const raw=fs.readFileSync(path.join(root,"A.txt")),tests=fs.readFileSync(path.join(root,"B.txt"));
 const hashes={A:sha(raw),B:sha(tests)};
 ensure(isDeepStrictEqual(JSON.parse(fs.readFileSync(path.join(root,"request.json"))),hashes),"identity");
 const graph=JSON.parse(raw),spec=JSON.parse(tests);
 ensure(spec.path===graph.entry,"entry identity");
 const result=runGraph(compileGraph(getTypescript(depRoot),graph),graph.entry,spec);
 process.stdout.write("IBIS_CHECK="+JSON.stringify({hashes,...result})+"\n");
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url))main();
