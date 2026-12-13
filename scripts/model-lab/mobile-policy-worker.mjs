// Candidate modules run only with fixed in-memory native-project fixtures. No real project writes.
import vm from 'node:vm';
import {readFileSync,existsSync} from 'node:fs';
import {createInterface} from 'node:readline';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
if(existsSync('/var/run/docker.sock')||existsSync('/run/docker.sock'))process.exit(2);
const paths=['mobile/scripts/set-version.mjs','mobile/scripts/version-policy.mjs'];
const sources=paths.map(p=>readFileSync(path.join(process.argv[2],p),'utf8'));
if(sources.some(s=>Buffer.byteLength(s)>6000)||sources.reduce((n,s)=>n+Buffer.byteLength(s),0)>9000)process.exit(2);
const gradlePath='/candidate/mobile/android/app/build.gradle',pbxPath='/candidate/mobile/ios/App/App.xcodeproj/project.pbxproj';
const defaultGradle='// keep this comment\nandroid { defaultConfig {\n versionName "1.0.0"\n versionCode 5\n } }\n';
const defaultPbx='// keep debug and release\nMARKETING_VERSION = 1.0.0;\nCURRENT_PROJECT_VERSION = 5;\nMARKETING_VERSION = 1.0.0;\nCURRENT_PROJECT_VERSION = 5;\n';
async function run(p) {
 if(!['value','args','cli','wire','rewrite','read_current'].includes(p.action))throw Error('bad action');
 const files={[gradlePath]:p.gradle??defaultGradle,[pbxPath]:p.pbx??defaultPbx},reads=[],writes=[],logs=[];
 if(Object.values(files).some(s=>typeof s!=='string'||Buffer.byteLength(s)>8192)||!Array.isArray(p.args??[])||(p.args??[]).some(s=>typeof s!=='string'||s.length>512))throw Error('bad fixture');
 const context=vm.createContext({},{codeGeneration:{strings:false,wasm:false}});
 const stop={};let status=0,exited=false;
 const processShim=Object.freeze({argv:Object.freeze(['node',p.action==='cli'?'/candidate/'+paths[0]:'/not-a-cli',...(p.args??[])]),exit(code=0){if(!exited){status=code;exited=true;}throw stop;}});
 const log=(...a)=>{if(logs.join('').length>8192)throw Error('output limit');logs.push(a.map(String).join(' '));};
 const fakeFs={readFileSync(p){if(!Object.hasOwn(files,p))throw Error('unapproved read');reads.push(p);return files[p];},writeFileSync(p,value){if(!Object.hasOwn(files,p)||typeof value!=='string'||Buffer.byteLength(value)>8192)throw Error('unapproved write');writes.push(p);files[p]=value;}};
 context.process=processShim;context.console=Object.freeze({log,error:log,warn:log});
 const modules=new Map();
 function synthetic(name,values){const m=new vm.SyntheticModule(Object.keys(values),function(){for(const [k,v]of Object.entries(values))this.setExport(k,v);},{context,identifier:name});modules.set(name,m);return m;}
 synthetic('node:fs',fakeFs);synthetic('node:path',{dirname:path.dirname,join:path.join});synthetic('node:url',{fileURLToPath});
 const policy=p.helper_fault?'export function parseVersion(v){return v;} export function parseBuild(v){return Number(v);} export function parseArgs(){throw new Error("BMC_HELPER_WIRE");}':sources[1];
 for(const [i,pth]of paths.entries())modules.set('file:///candidate/'+pth,new vm.SourceTextModule(i?policy:sources[0],{context,identifier:'file:///candidate/'+pth,initializeImportMeta(meta){meta.url='file:///candidate/'+pth;},importModuleDynamically(){throw Error('dynamic import forbidden');}}));
 const entry=modules.get('file:///candidate/'+paths[0]),helper=modules.get('file:///candidate/'+paths[1]);
 const link=(name,from)=>{if(name==='./version-policy.mjs'&&from.identifier===entry.identifier)return helper;if(['node:fs','node:path','node:url'].includes(name)&&from.identifier===entry.identifier)return modules.get(name);throw Error('unapproved import');};
 const bounded=async promise=>{let id;try{return await Promise.race([promise,new Promise((_,reject)=>{id=setTimeout(()=>reject(Error('module timeout')),500);})]);}finally{clearTimeout(id);}};
 let returned=true,value=null,error=null,errorKind=null;
 try {
  await bounded(entry.link(link));if(helper.status==='unlinked')await bounded(helper.link(link));
  await bounded(helper.evaluate({timeout:100}));await bounded(entry.evaluate({timeout:100}));
  context.__main=entry.namespace;context.__helper=helper.namespace;context.__spec=p;
  if(p.action==='wire')value={version:entry.namespace.parseVersion===helper.namespace.parseVersion&&typeof helper.namespace.parseVersion==='function',build:entry.namespace.parseBuild===helper.namespace.parseBuild&&typeof helper.namespace.parseBuild==='function',args:typeof helper.namespace.parseArgs==='function'};
  else if(p.action==='value') {
   if(!['parseVersion','parseBuild'].includes(p.method))throw Error('bad method');
   value=new vm.Script(`let v=__spec.value;switch(__spec.shape){case 'undefined':v=undefined;break;case 'boxed':v=new String(v);break;case 'coercible':v={toString(){return __spec.value;}};break;case 'nan':v=NaN;break;case 'infinity':v=Infinity;break;} __helper[__spec.method](v)`).runInContext(context,{timeout:100});
  } else if(p.action==='args')value=new vm.Script('__helper.parseArgs(__spec.value)').runInContext(context,{timeout:100});
  else if(p.action==='read_current')value=new vm.Script('__main.readCurrent(__spec.text)').runInContext(context,{timeout:100});
  else if(p.action==='rewrite') {
   if(!['bumpGradle','bumpPbxproj'].includes(p.method))throw Error('bad method');
   value=new vm.Script('__main[__spec.method](__spec.text,{version:__spec.version,build:__spec.build})').runInContext(context,{timeout:100});
  }
 }catch(e){if(e!==stop){returned=false;error=String(e?.message??'candidate error').slice(0,500);errorKind=entry.status==='errored'?'initialization_failed':'candidate_error';}}
 if(value!==null&&typeof value==='object'&&typeof value.then==='function'){returned=false;error='async result forbidden';value=null;}
 return {returned,value,error,error_kind:errorKind,status,files,reads,writes,logs};
}
console.log('BMC_BENCH '+JSON.stringify({ready:true}));
createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',async line=>{let p;try{if(Buffer.byteLength(line)>20000)throw Error('frame too large');p=JSON.parse(line);if(p.op!=='run')throw Error('bad operation');const value=await run(p);const reply=JSON.stringify({id:p.id,ok:true,value});if(Buffer.byteLength(reply)>20000)throw Error('reply too large');console.log('BMC_BENCH '+reply);}catch(_){console.log('BMC_BENCH '+JSON.stringify({id:p?.id,ok:false,error:'isolated_mobile_fixture_failed'}));}});
