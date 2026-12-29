/* Owner-provisioning only: qualify public dependency files in the disposable
   image, with a local virtual store and no links to the temporary cache.
   Never traverse links for permission changes; never touch the base image's
   existing application files or host mounts. */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { runtime } from "./autonomous_original_vitest.mjs";

const need=(ok,reason)=>{if(!ok){const e=Error(reason);e.code="IBIS_LAYOUT_UNAVAILABLE";throw e}};
const beneath=(p,r)=>p===r||p.startsWith(r+path.sep);

export function prepareLayout(project){
  const root=fs.realpathSync(project);
  need(root===project&&fs.lstatSync(root).isDirectory(),"native project directory identity");
  const nm=path.join(root,"node_modules");
  need(fs.lstatSync(nm).isDirectory()&&fs.realpathSync(nm)===nm,
       "native local node_modules directory");
  let count=0;
  function walk(p){
    need(++count<=50000,"bounded native dependency inventory");
    const s=fs.lstatSync(p);
    if(s.isSymbolicLink()){
      // Only validate links; never chmod through them.
      need(beneath(fs.realpathSync(p),nm),"native link outside local dependency store");
      return;
    }
    if(s.isDirectory()){
      fs.chmodSync(p,0o755);
      for(const name of fs.readdirSync(p))walk(path.join(p,name));
    }else{
      need(s.isFile(),"unsupported native dependency file type");
      fs.chmodSync(p,(s.mode&0o111)?0o755:0o644);
    }
  }
  fs.chmodSync(root,0o755);
  walk(nm);
  return count;
}

function main(){
  const project="/ibis-native-vendor";
  const phase=process.argv[2];
  need(process.argv.length===3&&["prepare","after-cleanup"].includes(phase),"invalid layout qualification phase");
  const versions=JSON.parse(fs.readFileSync("/ibis-build/runtime-versions.json","utf8"));
  if(phase==="prepare"){
    const count=prepareLayout(project);
    console.log("Prepared readable local dependency layout ("+count+" entries).");
  }
  runtime(versions,project);
  console.log("Locked native runtime layout "+phase+" passed.");
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  try{main()}catch(e){
    // Paths / details from third-party files stay private. The verified
    // runtime resolver emits only fixed stage+code messages.
    const known=["IBIS_RUNTIME_UNAVAILABLE","IBIS_LAYOUT_UNAVAILABLE"].includes(e?.code);
    const code=["ENOENT","EACCES","EPERM","ENOTDIR","ELOOP"].includes(e?.code)?e.code:"invalid";
    console.error(known?e.message:"native layout "+process.argv[2]+" failed: "+code);
    process.exitCode=1;
  }
}
