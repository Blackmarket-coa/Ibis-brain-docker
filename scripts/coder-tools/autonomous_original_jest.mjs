/* Actual locked Jest/SWC, restricted to one unchanged backend unit test.
   The networkless read-only container is the security boundary. No repository
   configs, setup files, integration services, mocks or dynamic imports. */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const sha = x => crypto.createHash("sha256").update(x).digest("hex");
const need = (ok,reason) => {if(!ok)throw Error(reason)};
const exactKeys = (o,keys) => o&&typeof o==="object"&&!Array.isArray(o)
  &&JSON.stringify(Object.keys(o).sort())===JSON.stringify([...keys].sort());
const all = ["@swc/core","@swc/jest","@types/jest","@types/node","jest","typescript","ulid","zod"];
const runtimeImports = new Set(["ulid","zod"]);
const beneath = (p,r)=>p===r||p.startsWith(r+path.sep);
const sourcePath = p => typeof p==="string"&&/^backend\/src\/[A-Za-z0-9_./-]+\.(ts|js)$/.test(p)
  &&p.split("/").every(s=>s&&!s.startsWith(".")&&s!=="node_modules");
const testPath = p=>sourcePath(p)&&/\/__tests__\/[^/]+\.unit\.spec\.[jt]s$/.test(p);
const protectedPath = /auth|session|password|credential|secret|token|payment|stripe|checkout|wallet|permission|security|migration|blackmask|payout|disbursement|financial|hawala|legal|identity|oidc|mxid|entitlement|saml|rbac|access[-_]?control|sign[-_]?in|sign[-_]?up|log[-_]?in|log[-_]?out|escrow|settlement|ledger|commission|refund|billing|dispute|chargeback|oracle[-_]?keys?|embed[-_]?keys?|(?:^|[/_.-])(?:sso|acl|cors|middlewares?|fees?)(?:$|[/_.-])/i;

function jsonFile(file,max=2**20) {
  const st=fs.statSync(file);need(st.isFile()&&st.size<=max,"bounded JSON file");
  const bytes=fs.readFileSync(file);need(bytes.length<=max,"bounded JSON file");return JSON.parse(bytes.toString("utf8"));
}

export function runtime(versions,root) {
  need(exactKeys(versions,all)&&Object.values(versions).every(v=>typeof v==="string"&&/^\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?$/.test(v)),"locked Jest versions");
  need(root==="/ibis-native-backend-jest","dedicated Jest image root required");
  const nm=fs.realpathSync(path.join(root,"node_modules"));
  need(nm===root+"/node_modules","local Jest dependencies required");
  const dirs={};
  for(const name of all){
    const dir=fs.realpathSync(path.join(nm,name)), mf=fs.realpathSync(path.join(dir,"package.json"));
    need(beneath(dir,nm)&&beneath(mf,dir),"Jest dependency outside selected image");
    const data=jsonFile(mf);
    need(data.name===name&&data.version===versions[name],"exact Jest direct dependency version");
    dirs[name]=dir;
  }
  const cli=fs.realpathSync(path.join(dirs.jest,"bin/jest.js"));
  need(beneath(cli,dirs.jest)&&fs.statSync(cli).isFile(),"Jest CLI identity");
  const transform=fs.realpathSync(createRequire(path.join(dirs["@swc/jest"],"package.json")).resolve("@swc/core/package.json"));
  need(beneath(transform,dirs["@swc/core"])&&jsonFile(transform).version===versions["@swc/core"],"Jest-resolved SWC mismatch");
  const requireFrom=createRequire(path.join(root,"package.json"));
  const transformer=fs.realpathSync(requireFrom.resolve("@swc/jest"));
  need(beneath(transformer,dirs["@swc/jest"]),"exact Jest transformer entrypoint");
  const ts=requireFrom("typescript");
  need(ts.version===versions.typescript,"exact TypeScript AST parser");
  return {dirs,cli,ts,transformer};
}

export function validatePack(ts,pack) {
  need(exactKeys(pack,["mode","head","entry","test","versions","files"])&&pack.mode==="suite"
       &&/^[a-f0-9]{40}$/.test(pack.head)&&sourcePath(pack.entry)&&!protectedPath.test(pack.entry)
       &&testPath(pack.test)&&!protectedPath.test(pack.test),"invalid backend suite scope");
  const names=Object.keys(pack.files);
  need(names.length>=2&&names.length<=16&&names.includes(pack.test)&&names.includes(pack.entry),"backend suite path count");
  let bytes=0;
  for(const name of names){
    const row=pack.files[name];
    need(sourcePath(name)&&!protectedPath.test(name)&&(name===pack.test||!/(?:\/__tests__\/|\.spec\.|\.test\.|\.d\.ts$)/.test(name))
         &&!/\/(?:api|models)\//.test(name)&&exactKeys(row,["blob","source","imports"])&&typeof row.source==="string","backend pinned source");
    const size=Buffer.byteLength(row.source);bytes+=size;
    need(size>0&&size<=24000&&bytes<=96000&&crypto.createHash("sha1").update("blob "+size+"\0").update(row.source).digest("hex")===row.blob,"backend source identity/size");
    const sf=ts.createSourceFile(name,row.source,ts.ScriptTarget.Latest,true);
    need(!sf.parseDiagnostics.length,"backend source parse");
    const imports=new Set();
    function walk(n){
      if(ts.isImportDeclaration(n)){
        need(n.importClause&&ts.isStringLiteral(n.moduleSpecifier)&&!n.attributes&&!n.assertClause,"unsupported backend import");
        if(!n.importClause.isTypeOnly)imports.add(n.moduleSpecifier.text);
      }
      if(ts.isExportDeclaration(n)&&n.moduleSpecifier){
        need(ts.isStringLiteral(n.moduleSpecifier)&&!n.attributes&&!n.assertClause,"unsupported backend reexport");
        if(!n.isTypeOnly)imports.add(n.moduleSpecifier.text);
      }
      need(!ts.isImportEqualsDeclaration(n)&&n.kind!==ts.SyntaxKind.ImportKeyword,"dynamic backend import");
      if(ts.isIdentifier(n))need(!n.text.startsWith("__ibis")&&!["jest","require","eval","Function","process","globalThis","global","module","exports","WebAssembly","Buffer","__dirname","__filename"].includes(n.text),"backend host or mock identifier");
      if(ts.isPropertyAccessExpression(n)&&["only","skip","todo","concurrent","failing"].includes(n.name.text)
             &&["test","it","describe","fit","xit","fdescribe","xdescribe"].includes(n.expression.getText(sf)))throw Error("filtered backend test");
      if(ts.isIdentifier(n))need(!["fit","xit","fdescribe","xdescribe"].includes(n.text),"filtered backend test");
      ts.forEachChild(n,walk);
    }
    walk(sf);
    need(JSON.stringify([...imports].sort())===JSON.stringify(Object.keys(row.imports).sort()),"backend AST import manifest mismatch");
    for(const [specifier,target] of Object.entries(row.imports)){
      if(runtimeImports.has(specifier)){need(target===specifier&&Object.hasOwn(pack.versions,specifier),"unlocked backend dependency");continue}
      need(specifier.startsWith("./")||specifier.startsWith("../"),"nonlocal backend import");
      const base=path.posix.normalize(path.posix.join(path.posix.dirname(name),specifier));
      const choices=/\.[jt]s$/.test(base)?[base]:[base+".ts",base+".js",base+"/index.ts",base+"/index.js"];
      need(choices.includes(target)&&Object.hasOwn(pack.files,target)&&target!==pack.test,"unbound backend import");
    }
  }
  need(Object.values(pack.files[pack.test].imports).includes(pack.entry),"backend test must import exact source");
}

export function parseReport(report,file,exitCode){
  need(report&&typeof report.success==="boolean"&&Array.isArray(report.testResults)&&report.testResults.length===1,"incomplete Jest result");
  const suite=report.testResults[0], rows=suite.assertionResults;
  need(path.resolve(suite.name)===path.resolve(file)&&Array.isArray(rows)&&rows.length>0&&rows.length<=100,"unexpected Jest suite");
  const seen=new Set(),cases=[];
  for(const item of rows){
    need(typeof item.fullName==="string"&&item.fullName.length>0&&item.fullName.length<=1000
         &&["passed","failed"].includes(item.status),"nonterminal Jest test case");
    const id=sha(item.fullName);need(!seen.has(id),"duplicate Jest case");seen.add(id);
    cases.push({id,passed:item.status==="passed"});
  }
  const passed=cases.filter(c=>c.passed).length;
  need(report.numTotalTests===cases.length&&report.numPassedTests===passed&&report.numFailedTests===cases.length-passed
       &&report.numTotalTestSuites===1&&report.numPendingTests===0&&(report.numTodoTests??0)===0
       &&report.numRuntimeErrorTestSuites===0&&report.success===(passed===cases.length)&&exitCode===(report.success?0:1),
       "Jest counts or exit disagreement");
  return cases;
}

function execute(pack,rt){
  const dir=fs.mkdtempSync("/tmp/ibis-jest-");
  try{
    const project=path.join(dir,"project");fs.mkdirSync(project,{mode:0o700});
    for(const [name,target] of Object.entries(rt.dirs)){
      const dest=path.join(project,"node_modules",name);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.symlinkSync(target,dest,"dir");
    }
    fs.writeFileSync(path.join(project,"package.json"),JSON.stringify({private:true,type:"commonjs"}));
    for(const [name,row] of Object.entries(pack.files)){
      const dest=path.join(project,name.slice("backend/".length));fs.mkdirSync(path.dirname(dest),{recursive:true});
      fs.writeFileSync(dest,row.source,{flag:"wx"});
    }
    const file=path.join(project,pack.test.slice("backend/".length)),report=path.join(dir,"result.json");
    const config=path.join(project,"ibis-jest.config.json");
    fs.writeFileSync(config,JSON.stringify({
      rootDir:project,testEnvironment:"node",testMatch:["**/src/**/__tests__/**/*.unit.spec.[jt]s"],
      transform:{"^.+\\.[jt]s$":[rt.transformer,{jsc:{parser:{syntax:"typescript",decorators:true}}}]},
      moduleFileExtensions:["js","ts","json"],setupFiles:[],setupFilesAfterEnv:[],
      cache:false,watch:false,collectCoverage:false,testTimeout:3000
    }));
    const result=spawnSync(process.execPath,[rt.cli,"--config",config,"--runInBand","--runTestsByPath",file,"--json","--outputFile",report],
      {cwd:project,env:{PATH:"/usr/local/bin:/usr/bin:/bin",HOME:dir,TMPDIR:dir,TZ:"UTC",CI:"true",NODE_ENV:"test",NO_COLOR:"1"},
       encoding:"utf8",timeout:50000,maxBuffer:512*1024,stdio:["ignore","pipe","pipe"]});
    need(!result.error&&result.signal===null&&[0,1].includes(result.status)&&fs.existsSync(report),"Jest runner incomplete");
    return parseReport(jsonFile(report),file,result.status);
  }finally{fs.rmSync(dir,{recursive:true,force:true})}
}

function main(){
  const [root,depRoot]=process.argv.slice(2),raw=fs.readFileSync(path.join(root,"A.txt")),hashes={A:sha(raw)};
  const request=jsonFile(path.join(root,"request.json"));need(exactKeys(request,["A"])&&request.A===hashes.A,"backend request digest");
  const pack=JSON.parse(raw);let versions={},cases=[],state="deferred",reason="backend Jest runtime or suite unavailable";
  try{
    need((pack.mode==="probe"&&exactKeys(pack,["mode","versions"]))||pack.mode==="suite","backend request mode");
    const rt=runtime(pack.versions,depRoot);versions=pack.versions;
    if(pack.mode==="probe"){state="runtime_ready";reason="exact locked Jest and SWC available"}
    else{validatePack(rt.ts,pack);cases=execute(pack,rt);state=cases.every(x=>x.passed)?"suite_passed":"suite_mismatch";
      reason="actual selected Jest unit test under trusted isolated config";}
  }catch{state="deferred";cases=[]}
  process.stdout.write("IBIS_CHECK="+JSON.stringify({hashes,state,reason,versions,cases})+"\n");
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url))main();
