/* Owner-invoked, registry-only pnpm bootstrap for the disposable image.
 * No npm, Corepack, lifecycle scripts, host package installs or downloaded
 * commands. Exact release metadata over authenticated TLS, SHA-512 check
 * before bounded extraction to a fresh directory. */
import fs from "node:fs";
import path from "node:path";
import https from "node:https";
import crypto from "node:crypto";
import zlib from "node:zlib";
import { fileURLToPath } from "node:url";

export const VERSION="11.28.8";
const REGISTRY="https://registry.npmjs.org";
const META=REGISTRY+"/pnpm/"+VERSION;
const TARBALL=REGISTRY+"/pnpm/-/pnpm-"+VERSION+".tgz";
const MAX_META=2**20, MAX_COMPRESSED=24*2**20, MAX_UNPACKED=64*2**20;
const need=(ok,reason)=>{if(!ok)throw Error(reason)};

export function metadata(obj) {
  need(obj&&obj.name==="pnpm"&&obj.version===VERSION&&obj.dist?.tarball===TARBALL,
       "pnpm pinned registry metadata identity");
  const value=obj.dist.integrity;
  need(typeof value==="string"&&/^sha512-[A-Za-z0-9+/]{86}==$/.test(value),"pnpm registry integrity format");
  const raw=Buffer.from(value.slice(7),"base64");
  need(raw.length===64&&raw.toString("base64")===value.slice(7),"pnpm canonical registry digest");
  return value;
}

function download(url,limit,accept){
  // Only the two fixed HTTPS endpoints are supported; no redirects, auth,
  // arbitrary URLs, unverified certificates, or unbounded response bodies.
  need(url===META||url===TARBALL,"unexpected pnpm registry URL");
  return new Promise((resolve,reject)=>{
    const chunks=[];let total=0;
    const req=https.get(url,{agent:false,signal:AbortSignal.timeout(120000),
      headers:{Accept:accept,"User-Agent":"ibis-owner-native-runtime/1.0"}},res=>{
      if(res.statusCode!==200){res.destroy();reject(Error("pnpm registry HTTP status "+res.statusCode));return}
      const length=res.headers["content-length"];
      if(length!==undefined&&(!/^\d+$/.test(length)||Number(length)>limit)){
        res.destroy();reject(Error("pnpm registry content length exceeds bound"));return;
      }
      res.on("data",chunk=>{
        total+=chunk.length;
        if(total>limit){res.destroy(Error("pnpm registry response exceeds bound"));return}
        chunks.push(chunk);
      });
      res.on("error",reject);
      res.on("aborted",()=>reject(Error("pnpm registry response interrupted")));
      res.on("end",()=>{
        if(total===0||(length!==undefined&&total!==Number(length)))return reject(Error("incomplete pnpm registry response"));
        resolve(Buffer.concat(chunks,total));
      });
    });
    req.on("error",reject);
    req.setTimeout(30000,()=>req.destroy(Error("pnpm registry inactivity timeout")));
  });
}

export function verifyArchive(compressed,integrity){
  need(Buffer.isBuffer(compressed)&&compressed.length>0&&compressed.length<=MAX_COMPRESSED,"pnpm archive compressed bound");
  const expected="sha512-"+crypto.createHash("sha512").update(compressed).digest("base64");
  need(integrity===expected,"pnpm downloaded archive integrity differs");
  return zlib.gunzipSync(compressed,{maxOutputLength:MAX_UNPACKED});
}

function ascii(buf){
  need(buf.every(x=>x<128),"non-ASCII archive header");
  const first=buf.indexOf(0);
  if(first!==-1){need(buf.subarray(first).every(x=>x===0),"archive field trailing bytes");return buf.subarray(0,first).toString("ascii")}
  return buf.toString("ascii");
}
function octal(buf){
  // POSIX numeric fields allow padding with NUL and spaces. No base-256.
  const str=buf.toString("ascii").replace(/^[\x00 ]+|[\x00 ]+$/g,"");
  need(/^[0-7]{1,12}$/.test(str),"unsupported archive number");
  const n=parseInt(str,8);
  need(Number.isSafeInteger(n)&&n>=0,"archive number bound");
  return n;
}

export function extractTar(tar,dest){
  need(Buffer.isBuffer(tar)&&tar.length>=1024&&tar.length<=MAX_UNPACKED&&tar.length%512===0,"pnpm tar archive bound");
  fs.mkdirSync(dest,{mode:0o700});
  const root=fs.realpathSync(dest);
  const seen=new Set();let offset=0,count=0,total=0,ended=false;
  while(offset+512<=tar.length){
    const header=tar.subarray(offset,offset+512);offset+=512;
    if(header.every(x=>x===0)){
      need(offset+512<=tar.length&&tar.subarray(offset).every(x=>x===0),"nonterminal archive end");
      ended=true;break;
    }
    const checksum=octal(header.subarray(148,156));
    const sum=header.reduce((s,b,i)=>s+(i>=148&&i<156?32:b),0);
    need(sum===checksum,"pnpm tar header checksum");
    need(["ustar","ustar "].includes(ascii(header.subarray(257,263))),"unsupported tar format");
    const name=ascii(header.subarray(0,100)),prefix=ascii(header.subarray(345,500));
    const member=(prefix?prefix+"/":"")+name;
    const type=header[156];const isDir=type===53;
    need(type===0||type===48||isDir,"archive links/special members unsupported");
    const clean=isDir?member.replace(/\/$/,""):member;
    const parts=clean.split("/");
    need(parts[0]==="package"&&parts.every(p=>p!=="."&&p!==".."&&/^[A-Za-z0-9._@+-]+$/.test(p)),
         "unsafe pnpm archive path");
    need(!seen.has(clean)&&++count<=4096&&clean.length<=512,"duplicate or oversized pnpm archive membership");
    seen.add(clean);
    const size=octal(header.subarray(124,136));
    const mode=octal(header.subarray(100,108));
    need(size<=32*2**20&&(!isDir||size===0)&&offset+Math.ceil(size/512)*512<=tar.length,
         "pnpm archive member bounds");
    total+=size;need(total<=MAX_UNPACKED,"pnpm archive total member bounds");
    const target=path.resolve(root,...parts.slice(1));
    need((target!==root&&target.startsWith(root+path.sep))||(target===root&&isDir),"archive member outside destination");
    if(isDir)fs.mkdirSync(target,{recursive:true,mode:0o755});
    else {
      fs.mkdirSync(path.dirname(target),{recursive:true,mode:0o755});
      fs.writeFileSync(target,tar.subarray(offset,offset+size),{flag:"wx",mode:(mode&0o111)?0o755:0o644});
    }
    offset+=Math.ceil(size/512)*512;
  }
  need(ended&&count>0,"incomplete pnpm tar archive");
  return count;
}

export function packageIdentity(dir,version=VERSION){
  const pkg=JSON.parse(fs.readFileSync(path.join(dir,"package.json"),"utf8"));
  need(pkg.name==="pnpm"&&pkg.version===version&&pkg.bin?.pnpm==="bin/pnpm.mjs",
       "pnpm bundled package identity");
  need(Object.keys(pkg.dependencies??{}).length===0&&Object.keys(pkg.optionalDependencies??{}).length===0,
       "pnpm package is not self-contained");
  for(const file of ["bin/pnpm.mjs","dist/pnpm.mjs"])need(fs.lstatSync(path.join(dir,file)).isFile(),"pnpm fixed entrypoint unavailable");
  return pkg.version;
}

async function main(){
  const project=process.argv[2]??"/ibis-native-vendor";
  need(process.argv.length<=3&&["/ibis-native-vendor","/ibis-native-backend-jest"].includes(project),"approved owner build root required");
  const metadataBytes=await download(META,MAX_META,"application/json");
  const integrity=metadata(JSON.parse(metadataBytes.toString("utf8")));
  const compressed=await download(TARBALL,MAX_COMPRESSED,"application/octet-stream");
  const tar=verifyArchive(compressed,integrity);
  const dir="/tmp/ibis-pnpm/package";
  extractTar(tar,dir);
  const version=packageIdentity(dir);
  fs.writeFileSync(path.join(project,"manager.json"),JSON.stringify({version,integrity}),{flag:"wx"});
  console.log("Verified bundled pnpm "+version+" from pinned registry release.");
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  main().catch(e=>{console.error("pnpm bootstrap: "+e.message);process.exitCode=1});
}
