/* Trusted harness. Only literal JSON arguments/expected results. Whole module,
   runtime imports use literal data fixtures, never real module loading.
   The existing disposable Docker container (not vm) is the security boundary. */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import vm from "node:vm";
import {createRequire} from "node:module";
import {isDeepStrictEqual} from "node:util";
const root=process.argv[2], depRoot=process.argv[3];
const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
const raw=fs.readFileSync(path.join(root,"A.txt")), test=fs.readFileSync(path.join(root,"B.txt"));
const hashes={A:sha(raw),B:sha(test)};
if(!isDeepStrictEqual(JSON.parse(fs.readFileSync(path.join(root,"request.json"))),hashes))throw Error("identity");
const spec=JSON.parse(test);
const roots=[depRoot,"/app","/app/vendor-panel","/app/frontend","/app/storefront","/usr/src/app","/workspace"].filter(Boolean);
let ts;
for(const r of roots){
  const candidates=[r];
  const store=path.join(r,"node_modules",".pnpm");
  if(fs.existsSync(store))for(const n of fs.readdirSync(store).filter(n=>n.startsWith("typescript@")).slice(0,20))candidates.push(path.join(store,n));
  for(const c of candidates){
    let m;try{m=createRequire(path.join(c,"package.json"))("typescript")}catch{continue}
    if(m.version==="5.9.3"){ts=m;break}
  }
  if(ts)break;
}
if(!ts)throw Error("pinned TypeScript 5.9.3 required");
const source=raw.toString("utf8");
const code=ts.transpileModule(source,{fileName:spec.path,reportDiagnostics:true,compilerOptions:{
  target:ts.ScriptTarget.ES2020,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}});
if(code.diagnostics?.some(d=>d.category===ts.DiagnosticCategory.Error))throw Error("transpile diagnostics");
const sf=ts.createSourceFile(spec.path,source,ts.ScriptTarget.Latest,true);
const imports=new Set();
function walk(node){
  // Runtime imports must resolve to literal mocks; no eval or direct require.
  if(ts.isImportDeclaration(node)&&!node.importClause?.isTypeOnly){
    if(!node.importClause||!ts.isStringLiteral(node.moduleSpecifier))throw Error("side-effect import unsupported");
    imports.add(node.moduleSpecifier.text);
  }
  if(ts.isExportDeclaration(node)&&node.moduleSpecifier&&!node.isTypeOnly)throw Error("reexport unsupported");
  if(ts.isImportEqualsDeclaration(node)||node.kind===ts.SyntaxKind.ImportKeyword)throw Error("dynamic import unsupported");
  if(ts.isIdentifier(node)&&(node.text.startsWith("__ibis")||["require","eval","Function","process","globalThis","module","exports","WebAssembly"].includes(node.text)))throw Error("unsupported runtime identifier");
  ts.forEachChild(node,walk);
}
walk(sf);
function context(mocks){
 const c=vm.createContext(Object.create(null),{codeGeneration:{strings:false,wasm:false},microtaskMode:"afterEvaluate"});
 // Fixture registry and require function are created inside the context.
 for(const k of Object.keys(mocks))if(!imports.has(k))throw Error("fixture is not a source import");
 const init=`var module={exports:{}};var exports=module.exports;
 const __ibisMocks=JSON.parse(${JSON.stringify(JSON.stringify(mocks))});
 function require(name){
   if(!Object.hasOwn(__ibisMocks,name))throw Error("unsupported dependency");
   const m=Object.create(null);Object.defineProperty(m,"__esModule",{value:true});
   for(const [k,v] of Object.entries(__ibisMocks[name])){
     if(Object.hasOwn(v,"value"))m[k]=v.value;
     else if(Object.hasOwn(v,"return"))m[k]=(...args)=>JSON.parse(JSON.stringify(v.return));
     else m[k]=(...args)=>{const E={Error,TypeError,RangeError}[v.throws];throw new E("fixture");};
   }
   return m;
 }`;
 vm.runInContext(init,c,{timeout:1500});
 vm.runInContext(code.outputText,c,{timeout:1500});
 return c;
}
let surface=null;
const checks=Object.create(null);
for(const row of spec.cases){
 const ctx=context(row.mocks||{});
 const exported=JSON.parse(vm.runInContext("JSON.stringify(Object.keys(module.exports).sort())",ctx,{timeout:1500}));
 const current=[...exported,...[...imports].sort().map(n=>"import:"+n)];
 if(surface===null)surface=current;
 else if(!isDeepStrictEqual(surface,current))throw Error("unstable module surface");
 if(!exported.includes(row.export))throw Error("existing exported function required");
 // Input is a JSON string literal, not interpolated executable model code.
 const command=`var __ibisResult=null;
 (async()=>{const fn=module.exports[${JSON.stringify(row.export)}];
 if(typeof fn!=="function"){__ibisResult=JSON.stringify({unsupported:true});return;}
 try{const v=await fn(...JSON.parse(${JSON.stringify(JSON.stringify(row.args))}));
 if(v===undefined||typeof v==="function"){__ibisResult=JSON.stringify({unsupported:true});return;}
 __ibisResult=JSON.stringify({return:v});}catch(e){__ibisResult=JSON.stringify({throws:e?.name||"unknown"});}})()`;
 vm.runInContext(command,ctx,{timeout:1500});
 const resultText=vm.runInContext("__ibisResult",ctx,{timeout:1500});
 if(typeof resultText!=="string"||resultText.length>65536)throw Error("unresolved or oversized result");
 const result=JSON.parse(resultText);
 if(result.unsupported)throw Error("JSON-compatible function required");
 checks[row.id]=isDeepStrictEqual(result,row.expected);
}
process.stdout.write("IBIS_CHECK="+JSON.stringify({hashes,surface,checks})+"\n");
