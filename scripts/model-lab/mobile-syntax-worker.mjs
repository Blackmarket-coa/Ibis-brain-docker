// Parse both approved modules without linking, evaluating or importing candidate code.
import vm from 'node:vm';
import {readFileSync,existsSync} from 'node:fs';
import path from 'node:path';
import {createInterface} from 'node:readline';
if(existsSync('/var/run/docker.sock')||existsSync('/run/docker.sock'))process.exit(2);
const paths=['mobile/scripts/set-version.mjs','mobile/scripts/version-policy.mjs'];
const sources=paths.map(p=>readFileSync(path.join(process.argv[2],p),'utf8'));
if(sources.some(s=>Buffer.byteLength(s)>6000)||sources.reduce((n,s)=>n+Buffer.byteLength(s),0)>9000)process.exit(2);
let spent=false;
console.log('BMC_BENCH '+JSON.stringify({ready:true}));
createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',line=>{
 let request;
 try{
  if(Buffer.byteLength(line)>256)throw Error('invalid request');
  request=JSON.parse(line);
  if(spent)throw Error('syntax budget spent');spent=true;
  if(request.op!=='syntax'||Object.keys(request).sort().join(',')!=='id,op')throw Error('invalid operation');
  const files={};
  for(const [i,p]of paths.entries()){
   try{
    new vm.SourceTextModule(sources[i],{identifier:p,context:vm.createContext({},{codeGeneration:{strings:false,wasm:false}})});
    files[p]={syntax_valid:true,category:'none',identifier:null};
   }catch(error){
    // This is a compiler error: candidate code has never been evaluated.
    const name=/^Duplicate export of '([A-Za-z_$][A-Za-z0-9_$]{0,79})'$/.exec(error.message);
    files[p]={syntax_valid:false,category:name?'duplicate_export':'syntax_error',identifier:name?name[1]:null};
   }
  }
  console.log('BMC_BENCH '+JSON.stringify({id:request.id,ok:true,value:{files,scope:'parse-only-no-link-or-evaluation'}}));
 }catch(_){console.log('BMC_BENCH '+JSON.stringify({id:request?.id,ok:false,error:'syntax_protocol_rejected'}));}
});
