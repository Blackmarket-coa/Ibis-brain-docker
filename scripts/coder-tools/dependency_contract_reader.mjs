/* Trusted read-only reader in the pinned, networkless NodeImageChecks image.
   Never import, require, install or execute dependency code. */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import {isDeepStrictEqual} from "node:util";

const root=process.argv[2], depRoot=process.argv[3];
const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
const request=fs.readFileSync(path.join(root,"A.txt")), manifest=fs.readFileSync(path.join(root,"B.txt"));
const hashes={A:sha(request),B:sha(manifest)};
if(!isDeepStrictEqual(JSON.parse(fs.readFileSync(path.join(root,"request.json"))),hashes))throw Error("declaration input binding");
const targets=JSON.parse(request), pkg=JSON.parse(manifest);
const packagePattern=/^(?:@[a-z0-9][a-z0-9_.-]*\/)?[a-z0-9][a-z0-9_.-]*$/;
const versionPattern=/^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/;
const symbolPattern=/^[A-Z][A-Za-z0-9_$]{0,99}$/;
if(!Array.isArray(targets)||targets.length>2)throw Error("declaration request count");
const roots=[...new Set([depRoot,"/app","/app/vendor-panel","/app/frontend","/app/storefront","/usr/src/app","/workspace"].filter(Boolean))];
const inside=(base,p)=>p.startsWith(base+path.sep);
function readBound(file,maximum){
  const st=fs.lstatSync(file);if(!st.isFile()||st.size>maximum)return null;
  // The image filesystem is read-only; no external file or symlink is followed.
  return fs.readFileSync(file,"utf8");
}
function packageRoot(name,version){
  for(const r of roots){
    const modules=path.resolve(r,"node_modules");
    try{if(fs.realpathSync(modules)!==modules)continue}catch{continue}
    const candidates=[path.join(modules,name)], store=path.join(modules,".pnpm");
    try{
      if(fs.realpathSync(store)===store){
        const prefix=name.replace("/","+")+"@"+version;
        for(const n of fs.readdirSync(store).filter(n=>n===prefix||n.startsWith(prefix+"_")||n.startsWith(prefix+"(")).sort().slice(0,6)){
          candidates.push(path.join(store,n,"node_modules",name));
        }
      }
    }catch{}
    for(const candidate of candidates){
      try{
        const p=fs.realpathSync(candidate);if(!inside(modules,p)||!fs.statSync(p).isDirectory())continue;
        const config=readBound(path.join(p,"package.json"),65536);if(config===null)continue;
        const meta=JSON.parse(config);
        if(meta.name===name&&meta.version===version)return p;
      }catch{}
    }
  }
  return null;
}
function fileList(base){
  const files=[],pending=["" ];let seen=0;
  // Never traverse package symlinks or dependency subtrees. Bound entries and depth.
  while(pending.length&&seen<6000){
    const rel=pending.pop();let entries;
    try{entries=fs.readdirSync(path.join(base,rel),{withFileTypes:true}).sort((a,b)=>a.name.localeCompare(b.name))}catch{continue}
    for(const ent of entries){
      if(++seen>6000)break;
      if(!/^[A-Za-z0-9_.@-]+$/.test(ent.name)||ent.name.startsWith(".")||ent.name==="node_modules")continue;
      const p=rel?rel+"/"+ent.name:ent.name;
      if(ent.isDirectory()&&p.split("/").length<12)pending.push(p);
      else if(ent.isFile()&&/\.d\.(?:ts|mts|cts)$/.test(p)&&p.length<=240)files.push(p);
    }
  }
  return files;
}
function excerptsFor(target,base,remaining){
  const files=fileList(base),found=[],seen=new Set(),cache=new Map();let budget=4*1024*1024,readCount=0;
  const escape=s=>s.replace(/\$/g,"\\$");
  function parent(entry){
    const name=escape(entry.symbol);
    const match=new RegExp("\\b(?:interface|class)\\s+"+name+"\\s+extends\\s+([A-Z][A-Za-z0-9_$]{0,99})\\b").exec(entry.excerpt)
      ||new RegExp("\\btype\\s+"+name+"\\s*=\\s*([A-Z][A-Za-z0-9_$]{0,99})\\b").exec(entry.excerpt);
    return match?.[1];
  }
  function scan(wanted){
    if(!wanted.length||found.length>=remaining)return;
    const tokens=wanted.flatMap(w=>w.symbol.replace(/([a-z0-9])([A-Z])/g,"$1 $2").toLowerCase().split(" ").filter(t=>t.length>=4));
    const score=p=>tokens.reduce((n,t)=>n+(p.toLowerCase().includes(t)?1:0),0);
    const ordered=[...files].sort((a,b)=>score(b)-score(a)||a.localeCompare(b));
    for(const p of ordered.slice(0,300)){
      if(found.length>=remaining||wanted.every(w=>seen.has(w.symbol)))break;
      let text;
      if(cache.has(p))text=cache.get(p);
      else{
        if(readCount>=300||budget<=0)continue;
        readCount++;try{text=readBound(path.join(base,p),192*1024)}catch{continue}
        if(text===null||Buffer.byteLength(text)>budget)continue;
        budget-=Buffer.byteLength(text);cache.set(p,text);
      }
      for(const w of wanted){
        const symbol=w.symbol;
        if(seen.has(symbol)||found.length>=remaining)continue;
        const re=new RegExp("\\b(?:interface|type|class|enum|namespace|function|const)\\s+"+escape(symbol)+"\\b");
        const match=re.exec(text);if(!match)continue;
        const start=text.lastIndexOf("\n",match.index)+1;
        const excerpt=text.slice(start,start+2400);
        if(!re.test(excerpt))continue;
        found.push({package:target.package,version:target.version,symbol,path:p,excerpt,...(w.related_to?{related_to:w.related_to}:{})});seen.add(symbol);
      }
    }
  }
  scan(target.symbols.map(symbol=>({symbol})));
  // Follow at most one simple same-package parent for each direct declaration.
  // The global excerpt, byte and file bounds remain unchanged.
  const parents=found.flatMap(entry=>{const p=parent(entry);return p&&!seen.has(p)?[{symbol:p,related_to:entry.symbol}]:[]});
  scan(parents);
  return found;
}
const excerpts=[];
for(const target of targets){
  if(!target||Object.keys(target).sort().join(",")!=="package,symbols,version"||!packagePattern.test(target.package)||!versionPattern.test(target.version)||!Array.isArray(target.symbols)||target.symbols.length<1||target.symbols.length>6||!target.symbols.every(s=>typeof s==="string"&&symbolPattern.test(s)))throw Error("declaration request schema");
  const versions=[pkg.dependencies,pkg.devDependencies,pkg.peerDependencies].flatMap(d=>d&&typeof d[target.package]==="string"?[d[target.package]]:[]);
  if(!versions.length||versions.some(v=>v!==target.version))throw Error("manifest version binding");
  if(excerpts.length>=4)break;
  const base=packageRoot(target.package,target.version);
  if(base)excerpts.push(...excerptsFor(target,base,4-excerpts.length));
}
process.stdout.write("IBIS_CHECK="+JSON.stringify({hashes,excerpts})+"\n");
