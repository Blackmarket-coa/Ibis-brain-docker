/*
 * Select unchanged top-level declarations for a narrowly isolated helper test.
 * Never import or execute repository code here. TypeScript is the same pinned
 * parser used by the native runner. The result is an observation of a projection,
 * NOT equivalence of the original module, full suite, or proof of a defect.
 */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";

const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
const need=(ok,reason)=>{if(!ok)throw Error(reason)};
const allowedGlobals=new Set(["undefined","NaN","Infinity","Math","Number","String","Boolean","Array","Object","JSON","Date","Map","Set","RegExp","Error","TypeError","RangeError","parseInt","parseFloat","isNaN","isFinite","BigInt"]);
const blocked=new Set(["require","eval","Function","process","globalThis","module","exports","WebAssembly","Buffer","__dirname","__filename","fetch","XMLHttpRequest","window","document","localStorage","sessionStorage","navigator","vi"]);
const vitestNames=new Set(["describe","it","test","expect","beforeEach","afterEach","beforeAll","afterAll"]);
const validName=n=>/^[A-Za-z_$][A-Za-z0-9_$]{0,99}$/.test(n);
const validPath=p=>typeof p==="string"&&/^vendor-panel\/src\/[A-Za-z0-9_./-]+\.(ts|tsx|js|jsx)$/.test(p)&&p.split("/").every(x=>x&&!x.startsWith(".")&&x!=="node_modules");
const specFor=entry=>"./"+path.posix.basename(entry).replace(/\.[jt]sx?$/,"");

function parse(ts,name,source){
  const f=ts.createSourceFile(name,source,ts.ScriptTarget.Latest,true);
  need(!f.parseDiagnostics.length,"parse");return f;
}
function safety(ts,node){
  function walk(n){
    need(!ts.isImportEqualsDeclaration(n)&&n.kind!==ts.SyntaxKind.ImportKeyword
      &&n.kind!==ts.SyntaxKind.ThisKeyword&&n.kind!==ts.SyntaxKind.SuperKeyword,"dynamic_or_context");
    if(ts.isIdentifier(n))need(!blocked.has(n.text)&&!n.text.startsWith("__ibis"),"host_or_mock");
    ts.forEachChild(n,walk);
  }
  walk(node);
}
function staticValue(ts,n){
  if(!n)return false;
  if(ts.isParenthesizedExpression(n)||ts.isAsExpression(n)||ts.isSatisfiesExpression(n))return staticValue(ts,n.expression);
  if(ts.isStringLiteral(n)||ts.isNumericLiteral(n)||ts.isNoSubstitutionTemplateLiteral(n)||[ts.SyntaxKind.TrueKeyword,ts.SyntaxKind.FalseKeyword,ts.SyntaxKind.NullKeyword].includes(n.kind))return true;
  if(ts.isPrefixUnaryExpression(n))return [ts.SyntaxKind.PlusToken,ts.SyntaxKind.MinusToken].includes(n.operator)&&ts.isNumericLiteral(n.operand);
  if(ts.isArrayLiteralExpression(n))return n.elements.every(x=>staticValue(ts,x));
  if(ts.isObjectLiteralExpression(n))return n.properties.every(p=>ts.isPropertyAssignment(p)&&
      (ts.isIdentifier(p.name)||ts.isStringLiteral(p.name)||ts.isNumericLiteral(p.name))&&staticValue(ts,p.initializer));
  return false;
}
function callable(ts,n){
  return n&&(ts.isArrowFunction(n)||ts.isFunctionExpression(n))&&!n.asteriskToken&&
    !n.modifiers?.some(m=>m.kind===ts.SyntaxKind.AsyncKeyword);
}
function importNames(ts,clause){
  if(!clause)return [];
  const out=[];if(clause.name)out.push(clause.name.text);
  const nb=clause.namedBindings;
  if(nb){if(ts.isNamespaceImport(nb))out.push(nb.name.text);else for(const el of nb.elements)out.push(el.name.text)}
  return out;
}
function testImports(ts,input,test){
  const f=parse(ts,input.test,test),spec=specFor(input.entry),names=new Set();
  let found=false,runner=false;
  need(path.posix.dirname(input.test)===path.posix.dirname(input.entry),"test_scope");
  safety(ts,f);
  for(const s of f.statements){
    if(ts.isExportDeclaration(s)||ts.isExportAssignment(s))throw Error("test_scope");
    if(!ts.isImportDeclaration(s))continue;
    const c=s.importClause,m=s.moduleSpecifier;
    need(c&&ts.isStringLiteral(m)&&!s.attributes&&!s.assertClause,"test_scope");
    if(c.isTypeOnly)continue;
    need(!c.name&&c.namedBindings&&ts.isNamedImports(c.namedBindings),"test_scope");
    const values=c.namedBindings.elements.filter(e=>!e.isTypeOnly);
    // All-type inline imports are unsupported by the unchanged native runner.
    need(values.length>0,"test_scope");
    if(m.text==="vitest"){
      need(!runner&&values.every(e=>vitestNames.has((e.propertyName??e.name).text)),"test_scope");runner=true;
    }else{
      need(m.text===spec&&!found,"test_scope");found=true;
      for(const e of values){const name=(e.propertyName??e.name).text;need(validName(name)&&!names.has(name),"test_scope");names.add(name)}
    }
  }
  need(found&&runner&&names.size>0&&names.size<=16,"test_scope");
  return {names:[...names].sort(),specifier:spec};
}

// Examine emitted JS only for runtime references. A no-resolution/no-lib
// in-memory compiler host guarantees analysis never opens a repo path.
function unknownRuntimeNames(ts,projection,name){
  const emitted=ts.transpileModule(projection,{fileName:name,reportDiagnostics:true,compilerOptions:{
    target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.ReactJSX}});
  need(!emitted.diagnostics?.some(d=>d.category===ts.DiagnosticCategory.Error),"emit");
  const file="/projection.js",sf=parse(ts,file,emitted.outputText);
  safety(ts,sf);
  need(!sf.statements.some(s=>ts.isImportDeclaration(s)||ts.isImportEqualsDeclaration(s)||
    (ts.isExportDeclaration(s)&&s.moduleSpecifier)||ts.isExportAssignment(s)),"runtime_import");
  const options={allowJs:true,checkJs:true,noLib:true,noResolve:true,skipLibCheck:true,target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext};
  const host={getSourceFile:n=>n===file?sf:undefined,getDefaultLibFileName:()=>"/none.d.ts",
    writeFile:()=>{throw Error("emit")},getCurrentDirectory:()=>"/",getDirectories:()=>[],
    fileExists:n=>n===file,readFile:n=>n===file?emitted.outputText:undefined,
    getCanonicalFileName:n=>n,useCaseSensitiveFileNames:()=>true,getNewLine:()=>"\n"};
  const checker=ts.createProgram([file],options,host).getTypeChecker(),unknown=new Set();
  function walk(n){
    if(ts.isIdentifier(n)){
      const p=n.parent;
      // A noncomputed property key is not a lexical reference. A shorthand
      // key is a reference to the value binding, so handle it separately.
      const staticKey=(ts.isPropertyAccessExpression(p)&&p.name===n)||
        ((ts.isPropertyAssignment(p)||ts.isMethodDeclaration(p)||ts.isGetAccessorDeclaration(p)||ts.isSetAccessorDeclaration(p))&&p.name===n)||
        (ts.isBindingElement(p)&&p.propertyName===n);
      if(!staticKey){
        const symbol=ts.isShorthandPropertyAssignment(p)&&p.name===n?
          checker.getShorthandAssignmentValueSymbol(p):checker.getSymbolAtLocation(n);
        if(!symbol||!symbol.declarations?.length)unknown.add(n.text);
      }
    }
    ts.forEachChild(n,walk);
  }
  walk(sf);return unknown;
}

export function project(ts,input,test){
  need(input&&validPath(input.entry)&&validPath(input.test)&&typeof input.source==="string"
       &&Buffer.byteLength(input.source)>0&&Buffer.byteLength(input.source)<=24000
       &&typeof test==="string"&&Buffer.byteLength(test)>0&&Buffer.byteLength(test)<=24000,"input");
  const {names,specifier}=testImports(ts,input,test),sf=parse(ts,input.entry,input.source);
  const declarations=new Map(),imports=new Set(),allTypes=new Set();
  const add=(name,s,ok,exported)=>{need(validName(name)&&!declarations.has(name)&&!imports.has(name),"source_scope");
    declarations.set(name,{s,ok,exported})};
  for(const s of sf.statements){
    if(ts.isImportDeclaration(s)){
      need(s.importClause&&ts.isStringLiteral(s.moduleSpecifier)&&!s.attributes&&!s.assertClause,"source_scope");
      for(const n of importNames(ts,s.importClause)){need(!imports.has(n)&&!declarations.has(n),"source_scope");imports.add(n)}
      continue;
    }
    if(ts.isInterfaceDeclaration(s)||ts.isTypeAliasDeclaration(s)){allTypes.add(s.name.text);continue}
    const mods=s.modifiers??[],exported=mods.some(m=>m.kind===ts.SyntaxKind.ExportKeyword);
    const plain=mods.every(m=>m.kind===ts.SyntaxKind.ExportKeyword);
    if(ts.isFunctionDeclaration(s)&&s.name){
      add(s.name.text,s,!!s.body&&plain&&!s.asteriskToken,exported);continue;
    }
    if(ts.isVariableStatement(s)){
      const ds=s.declarationList.declarations;
      need(ds.length===1&&ts.isIdentifier(ds[0].name),"source_scope");
      const d=ds[0];
      add(d.name.text,s,plain&&!!(s.declarationList.flags&ts.NodeFlags.Const)&&
        (callable(ts,d.initializer)||staticValue(ts,d.initializer)),exported);continue;
    }
    // Reject top-level mutations, statements, reexports, classes, enums, etc.
    throw Error("source_scope");
  }
  const included=new Set();
  function include(n,exported=false){
    const d=declarations.get(n);
    need(d&&d.ok&&(!exported||d.exported),"unsupported_declaration");
    safety(ts,d.s);included.add(n);need(included.size<=24,"closure_bound");
  }
  for(const n of names)include(n,true);
  let spans,projection;
  for(let iteration=0;iteration<=24;iteration++){
    spans=[...included].map(n=>declarations.get(n).s).sort((a,b)=>a.pos-b.pos)
      .map(s=>[Buffer.byteLength(input.source.slice(0,s.getStart(sf))),Buffer.byteLength(input.source.slice(0,s.end))]);
    const raw=Buffer.from(input.source);
    projection=spans.map(([a,b])=>raw.subarray(a,b).toString("utf8")).join("\n")+"\n";
    const unknown=unknownRuntimeNames(ts,projection,input.entry);
    let changed=false;
    for(const n of unknown){
      need(!imports.has(n)&&!allTypes.has(n),"runtime_dependency");
      if(declarations.has(n)){need(!included.has(n),"unresolved_binding");include(n);changed=true}
      else need(allowedGlobals.has(n),"runtime_dependency");
    }
    if(!changed)return {names,specifier,spans,projection_sha256:sha(projection)};
  }
  throw Error("closure_bound");
}

export function selftest(ts){
  const input={entry:"vendor-panel/src/a.ts",test:"vendor-panel/src/a.spec.ts",
    source:'import { Remote } from "remote"; import { T } from "types"; const k=2; function twice(x:T){return x*k}\nexport function f(x:T){return twice(x)}\nexport const api=()=>Remote()'};
  const test='import {it,expect} from "vitest"; import {f} from "./a"; it("case",()=>expect(f(2)).toBe(4))';
  const good=project(ts,input,test);
  need(good.names.join()==="f"&&good.spans.length===3,"selftest");
  const data=Buffer.from(input.source), projected=good.spans.map(([a,b])=>data.subarray(a,b).toString()).join("\n")+"\n";
  need(projected.includes("const k=2")&&projected.includes("function twice")&&!projected.includes("Remote")&&sha(projected)===good.projection_sha256,"selftest");
  for(const [source,t] of [
    [input.source,test.replaceAll("f(","api(").replace("{f}","{api}")],
    [input.source,test+'\nimport {readFileSync} from "fs"'],
    [input.source,test+'\nimport("remote")'],
    ['import { Math } from "remote"; export const f=()=>Math.x',test],
    ['export const f=()=>unknownBinding',test],
    ['export let f=()=>2',test],
    ['const k=2; k++; export const f=()=>k',test],
    ['export const f=()=>fetch("https://example.invalid")',test],
  ]){
    let rejected=false;try{project(ts,{...input,source},t)}catch{rejected=true}
    need(rejected,"selftest");
  }
  // Lexical shadowing and static property names must not be treated as an
  // imported runtime value; Unicode byte spans must survive reconstruction.
  const shadow=project(ts,{...input,source:'import { remote } from "remote";\nconst unused="é";\nexport const f=(remote:number)=>({ remote, label:"é" }).remote'},test);
  need(shadow.names.join()==="f"&&shadow.spans.length===1,"selftest");
}

function typescript(depRoot){
  for(const root of [...new Set([depRoot,"/app/vendor-panel","/app","/app/frontend","/usr/src/app","/workspace"].filter(Boolean))]){
    const store=path.join(root,"node_modules",".pnpm");
    let candidates=[root];
    if(fs.existsSync(store))candidates.push(...fs.readdirSync(store).filter(n=>n.startsWith("typescript@")).slice(0,20).map(n=>path.join(store,n)));
    for(const p of candidates){try{const ts=createRequire(path.join(p,"package.json"))("typescript");if(ts.version==="5.9.3")return ts}catch{}}
  }
  throw Error("parser_unavailable");
}
function main(){
  const [root,depRoot]=process.argv.slice(2);
  const a=fs.readFileSync(path.join(root,"A.txt")),b=fs.readFileSync(path.join(root,"B.txt")),hashes={A:sha(a),B:sha(b)};
  const supplied=JSON.parse(fs.readFileSync(path.join(root,"request.json")));
  need(Object.keys(supplied).length===2&&supplied.A===hashes.A&&supplied.B===hashes.B,"input_binding");
  let result={hashes,state:"deferred",reason:"unsupported",names:[],specifier:null,spans:[],projection_sha256:null};
  const reasons=new Set(["parser_unavailable","selftest","parse","dynamic_or_context","host_or_mock","test_scope","source_scope","unsupported_declaration","emit","runtime_import","runtime_dependency","unresolved_binding","closure_bound","input"]);
  try{
    const ts=typescript(depRoot);
    try{selftest(ts)}catch{throw Error("selftest")}
    const input=JSON.parse(a),test=b.toString("utf8");
    const qualified=project(ts,input,test);
    result={hashes,state:"projected",reason:"unchanged declaration spans; partial observation only",...qualified};
  }catch(e){result.reason=reasons.has(e?.message)?e.message:"unsupported"}
  process.stdout.write("IBIS_CHECK="+JSON.stringify(result)+"\n");
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url))main();
