/* Execute exactly one pinned existing test file via the real Vitest runner.
   No repository config, installation, runtime imports from model output, or
   live services. The disposable networkless Docker container is the security
   boundary; no raw test stdout, errors or environment values leave it. */
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const sha = x => crypto.createHash("sha256").update(x).digest("hex");
const need = (ok, reason) => { if (!ok) throw Error(reason); };
const packages = new Set(["vitest","vite","react","react-dom","date-fns","zod","lodash","@tanstack/react-query"]);
const validPath = p => /^vendor-panel\/src\/[A-Za-z0-9_./-]+\.(ts|tsx|js|jsx)$/.test(p)
  && p.split("/").every(x=>x&&!x.startsWith(".")&&x!=="node_modules");
const exactKeys = (o, keys) => o && typeof o==="object" && !Array.isArray(o)
  && JSON.stringify(Object.keys(o).sort())===JSON.stringify([...keys].sort());
const jsonFile = (p,max=2**20) => {
  need(fs.statSync(p).size<=max,"oversized JSON file");
  return JSON.parse(fs.readFileSync(p,"utf8"));
};
const beneath = (p, root) => p===root || p.startsWith(root+path.sep);

// Package manifests can carry large generated export maps (notably date-fns).
// Keep a separate, bounded metadata reader; no change to test-pack or report
// limits. Verify regular files and their location before reading any JSON.
const MAX_PACKAGE_METADATA=2**20;
function packageManifest(file, root){
  const reject=code=>{const error=Error("package metadata rejected");error.code=code;throw error};
  const resolved=fs.realpathSync(file);
  if(!beneath(resolved,root))reject("METADATA_OUTSIDE_ROOT");
  const st=fs.statSync(resolved);
  if(!st.isFile())reject("METADATA_NOT_FILE");
  if(st.size>MAX_PACKAGE_METADATA)reject("METADATA_TOO_LARGE");
  const raw=fs.readFileSync(resolved);
  if(raw.length>MAX_PACKAGE_METADATA)reject("METADATA_TOO_LARGE");
  let info;
  try{info=JSON.parse(raw.toString("utf8"))}
  catch{reject("METADATA_INVALID_JSON")}
  if(!info||typeof info!=="object"||Array.isArray(info)
    ||!Object.hasOwn(info,"name")||typeof info.name!=="string"
    ||!Object.hasOwn(info,"version")||typeof info.version!=="string")reject("METADATA_INVALID_SHAPE");
  return info;
}


function roots(depRoot) {
  return [...new Set([depRoot,"/app/vendor-panel","/app","/app/frontend","/usr/src/app","/workspace"]
    .filter(r=>typeof r==="string"&&r.startsWith("/")&&!beneath(r,"/tmp")&&!beneath(r,"/lab")))];
}

export function runtime(versions, depRoot) {
  need(Object.keys(versions).every(k=>packages.has(k)&&/^\d+\.\d+\.\d+(?:-[\w.-]+)?$/.test(versions[k]))
       && versions.vitest&&versions.vite,"invalid locked version set");
  const matches=new Map();
  let selectedFailure="root:missing";
  // The only exported failure details are bounded stage labels and known
  // filesystem/resolver codes. Never echo raw paths, metadata or exceptions.
  const safeCode=e=>["ENOENT","EACCES","EPERM","ENOTDIR","ELOOP",
    "ERR_PACKAGE_PATH_NOT_EXPORTED","MODULE_NOT_FOUND","METADATA_OUTSIDE_ROOT",
    "METADATA_NOT_FILE","METADATA_TOO_LARGE","METADATA_INVALID_JSON","METADATA_INVALID_SHAPE"].includes(e?.code)?e.code:"invalid";
  for (const root of roots(depRoot)) {
    let stage="node_modules";
    try {
      const nm=fs.realpathSync(path.join(root,"node_modules"));
      stage="root-location";
      need(!beneath(nm,"/tmp")&&!beneath(nm,"/lab"),"dependency root must be read-only image");
      const dirs={};
      for (const [name,version] of Object.entries(versions)) {
        stage=name+":path";
        const dir=fs.realpathSync(path.join(nm,name));
        stage=name+":location";
        need(beneath(dir,nm),"dependency outside selected image node_modules");
        stage=name+":metadata";
        const info=packageManifest(path.join(dir,"package.json"),dir);
        stage=name+":version";
        need(info.name===name&&info.version===version,"locked dependency version mismatch");
        dirs[name]=dir;
      }
      stage="vitest:entrypoint";
      const cli=fs.realpathSync(path.join(dirs.vitest,"vitest.mjs"));
      need(beneath(cli,dirs.vitest),"invalid Vitest entrypoint");
      // Check the actual Vite package resolved from the selected runner, not
      // merely an unrelated Vite entry at the image root.
      stage="vitest:vite-resolution";
      const vite=fs.realpathSync(createRequire(cli).resolve("vite/package.json"));
      stage="vitest:vite-metadata";
      const viteInfo=packageManifest(vite,nm);
      need(viteInfo.name==="vite"&&viteInfo.version===versions.vite,
           "Vitest-resolved Vite version mismatch");
      matches.set(nm,{nm,dirs,cli});
    } catch(e) {
      if(root===depRoot) selectedFailure=stage+":"+safeCode(e);
    }
  }
  if(matches.size!==1){
    const failure=matches.size?"ambiguous roots":selectedFailure;
    const error=Error("locked Vitest runtime unavailable: "+failure);
    error.code="IBIS_RUNTIME_UNAVAILABLE";throw error;
  }
  return [...matches.values()][0];
}

function typescript(depRoot) {
  for (const root of roots(depRoot)) {
    const store=path.join(root,"node_modules",".pnpm");
    let candidates=[root];
    if (fs.existsSync(store)) candidates.push(...fs.readdirSync(store).filter(n=>n.startsWith("typescript@")).slice(0,20).map(n=>path.join(store,n)));
    for (const p of candidates) {
      try { const ts=createRequire(path.join(p,"package.json"))("typescript"); if(ts.version==="5.9.3")return ts; } catch {}
    }
  }
  throw Error("pinned AST parser unavailable");
}

export function validatePack(ts,pack) {
  need(pack.mode==="suite"&&/^[a-f0-9]{40}$/.test(pack.head)&&validPath(pack.entry)&&validPath(pack.test)
       && /\.(?:test|spec)\.[jt]sx?$/.test(pack.test),"invalid suite scope");
  const paths=Object.keys(pack.files);
  need(paths.length>=2&&paths.length<=16&&paths.includes(pack.entry)&&paths.includes(pack.test),"suite path count");
  let bytes=0;
  for (const p of paths) {
    const row=pack.files[p];
    need(validPath(p)&&exactKeys(row,["blob","source","imports"])&&typeof row.source==="string","invalid source path");
    const size=Buffer.byteLength(row.source);bytes+=size;
    need(size>0&&size<=24000&&bytes<=96000,"source byte bound");
    need(crypto.createHash("sha1").update("blob "+size+"\0").update(row.source).digest("hex")===row.blob,"source blob mismatch");
    const sf=ts.createSourceFile(p,row.source,ts.ScriptTarget.Latest,true);
    need(!sf.parseDiagnostics.length,"source parse diagnostics");
    const imports=new Set(),mockTargets=new Set();
    function walk(n){
      if (ts.isImportDeclaration(n)) {
        need(n.importClause&&ts.isStringLiteral(n.moduleSpecifier)&&!n.attributes&&!n.assertClause,"unsupported import syntax");
        if (!n.importClause.isTypeOnly) imports.add(n.moduleSpecifier.text);
      }
      if (ts.isExportDeclaration(n)&&n.moduleSpecifier) {
        need(ts.isStringLiteral(n.moduleSpecifier)&&!n.attributes&&!n.assertClause,"unsupported reexport");
        if (!n.isTypeOnly) imports.add(n.moduleSpecifier.text);
      }
      need(!ts.isImportEqualsDeclaration(n)&&n.kind!==ts.SyntaxKind.ImportKeyword,"dynamic import unsupported");
      if (ts.isIdentifier(n)) need(!n.text.startsWith("__ibis")&&!["require","eval","Function","process","globalThis","module","exports","WebAssembly","Buffer","__dirname","__filename"].includes(n.text),"unsupported host identifier");
      if (ts.isCallExpression(n)&&ts.isPropertyAccessExpression(n.expression)
          && (n.expression.expression.getText(sf)==="vi") && ["mock","doMock","unmock","doUnmock","importActual","importMock"].includes(n.expression.name.text)) {
        need(n.arguments.length&&ts.isStringLiteral(n.arguments[0]),"nonliteral mock target");
        mockTargets.add(n.arguments[0].text);
      }
      ts.forEachChild(n,walk);
    }
    walk(sf);
    need(JSON.stringify([...imports].sort())===JSON.stringify(Object.keys(row.imports).sort()),"AST import manifest mismatch");
    for (const target of mockTargets) need(imports.has(target),"mock target not in static test closure");
    for (const [name,target] of Object.entries(row.imports)) {
      if (packages.has(name)) need(target===name&&Object.hasOwn(pack.versions,name),"unlocked package edge");
      else {
        need(name.startsWith("./")||name.startsWith("../")||name.startsWith("@/"),"nonlocal source edge");
        const base=name.startsWith("@/")?path.posix.normalize("vendor-panel/src/"+name.slice(2)):
          path.posix.normalize(path.posix.join(path.posix.dirname(p),name));
        const choices=/\.(?:ts|tsx|js|jsx)$/.test(base)?[base]:
          [".ts",".tsx",".js",".jsx"].flatMap(e=>[base+e,base+"/index"+e]);
        need(choices.includes(target)&&Object.hasOwn(pack.files,target),"unbound local source edge");
      }
    }
  }
  need(Object.values(pack.files[pack.test].imports).includes(pack.entry)&&pack.files[pack.test].imports.vitest==="vitest",
       "test not bound to original source and Vitest");
}

export function parseReport(report,file,exitCode) {
  // Vitest JSON reporter is Jest-compatible. Reject no tests, skipped/todo,
  // failed collection, multiple suites, duplicate IDs and inconsistent status.
  need(report&&typeof report.success==="boolean"&&Array.isArray(report.testResults)&&report.testResults.length===1,
       "incomplete original suite result");
  const suite=report.testResults[0], rows=suite.assertionResults;
  need(path.resolve(suite.name)===path.resolve(file)&&Array.isArray(rows)&&rows.length>0&&rows.length<=100,
       "unexpected suite or count");
  const cases=[],seen=new Set();
  for(const item of rows) {
    need(typeof item.fullName==="string"&&item.fullName.length>0&&item.fullName.length<=1000
      &&["passed","failed"].includes(item.status),"nonterminal original test case");
    const id=sha(item.fullName);
    need(!seen.has(id),"duplicate original test identity");seen.add(id);
    cases.push({id,passed:item.status==="passed"});
  }
  const passes=cases.filter(c=>c.passed).length;
  need(report.numTotalTests===cases.length&&report.numPassedTests===passes
       &&report.numFailedTests===cases.length-passes
       &&Number.isInteger(report.numTotalTestSuites)&&report.numTotalTestSuites>=1
       &&report.numTotalTestSuites<=101
       &&report.numPendingTests===0&&(report.numTodoTests??0)===0
       &&(report.numRuntimeErrorTestSuites??0)===0
       &&report.success===(passes===cases.length)&&exitCode===(report.success?0:1),
       "test count or exit disagreement");
  return cases;
}

function execute(pack, rt) {
  const dir=fs.mkdtempSync(path.join("/tmp","ibis-vitest-"));
  try{
    const project=path.join(dir,"project");
    fs.mkdirSync(project,{mode:0o700});
    const nm=path.join(project,"node_modules");fs.mkdirSync(nm);
    // Link only exact qualified direct packages. Vite may write its local
    // config cache into this private, writable node_modules directory.
    for (const [name,target] of Object.entries(rt.dirs)) {
      const dest=path.join(nm,name);
      fs.mkdirSync(path.dirname(dest),{recursive:true});fs.symlinkSync(target,dest,"dir");
    }
    fs.writeFileSync(path.join(project,"package.json"),JSON.stringify({private:true,type:"module"}));
    for (const [name,row] of Object.entries(pack.files)) {
      const dest=path.join(project,name.slice("vendor-panel/".length));
      fs.mkdirSync(path.dirname(dest),{recursive:true});fs.writeFileSync(dest,row.source,{flag:"wx"});
    }
    const rel=pack.test.slice("vendor-panel/".length), file=path.join(project,rel);
    const report=path.join(dir,"result.json"), config=path.join(project,"ibis-vitest.config.mjs");
    fs.writeFileSync(config,"export default "+JSON.stringify({
      root:project, resolve:{alias:{"@":path.join(project,"src")}},
      test:{environment:"node",globals:false,include:[rel],exclude:[],watch:false,isolate:true,
        fileParallelism:false,maxWorkers:1,minWorkers:1,pool:"forks",testTimeout:3000,hookTimeout:3000,
        passWithNoTests:false,reporters:["json"],outputFile:report}
    }));
    const result=spawnSync(process.execPath,[rt.cli,"run","--config",config],{cwd:project,env:{PATH:"/usr/local/bin:/usr/bin:/bin",HOME:dir,TMPDIR:dir,TZ:"UTC",CI:"true",NODE_ENV:"test",NO_COLOR:"1"},
      encoding:"utf8",timeout:50000,maxBuffer:512*1024,stdio:["ignore","pipe","pipe"]});
    need(!result.error&&result.signal===null&&[0,1].includes(result.status)&&fs.existsSync(report),"original runner incomplete or timed out");
    return parseReport(jsonFile(report),file,result.status);
  } finally {fs.rmSync(dir,{recursive:true,force:true});}
}

function main(){
  const [root,depRoot]=process.argv.slice(2), raw=fs.readFileSync(path.join(root,"A.txt"));
  const hashes={A:sha(raw)};
  need(exactKeys(jsonFile(path.join(root,"request.json")),["A"])&&jsonFile(path.join(root,"request.json")).A===hashes.A,"request hash mismatch");
  const pack=JSON.parse(raw);
  let state="deferred",reason="unsupported original suite runtime or input",versions={},cases=[];
  try{
    need(pack.mode==="probe"||pack.mode==="suite","invalid suite request");
    if(pack.mode==="suite") validatePack(typescript(depRoot),pack);
    const rt=runtime(pack.versions,depRoot);versions=pack.versions;
    if(pack.mode==="probe"){state="runtime_ready";reason="exact direct runner versions available";}
    else {
      cases=execute(pack,rt);state=cases.every(c=>c.passed)?"suite_passed":"suite_mismatch";
      reason="original selected test file under trusted node-only configuration";
    }
  }catch(e){
    // Report only harness-controlled reasons, not arbitrary repository/runtime
    // messages or raw stdout/stderr. No test count is valid on deferral.
    reason="original suite unavailable, unsupported, or incomplete";
    if(e?.code==="IBIS_RUNTIME_UNAVAILABLE") reason=e.message;
    if(e?.message==="pinned AST parser unavailable") reason=e.message;
    state="deferred";cases=[];
  }
  process.stdout.write("IBIS_CHECK="+JSON.stringify({hashes,state,reason,versions,cases})+"\n");
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url))main();
