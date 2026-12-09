// Protocol adapter only. Oracle/reference/test inputs are never mounted into Docker runtimes.
import { createInterface } from 'node:readline';
import { readFileSync } from 'node:fs';
import { createContext, SourceTextModule, runInContext } from 'node:vm';
// Docker is the security boundary; node:vm alone is not a sandbox.
const context = createContext({}, { codeGeneration: { strings: false, wasm: false } });
const module = new SourceTextModule(readFileSync(process.argv[2] + '/fresh-cache.mjs','utf8'),{ context });
await module.link(() => { throw new Error('Imports are excluded'); });
await module.evaluate({ timeout: 1000 });
context.FreshCache = module.namespace.FreshCache;
let cache, calls, controls, jobs;
const invoke = (method, args) => {
  context.cache=cache;context.method=method;context.args=args;
  try { return runInContext('cache[method](...args)',context,{ timeout:500 }); }
  finally { delete context.cache;delete context.method;delete context.args; }
};
function reset() {
  calls=[];controls=[];jobs=new Map();
  const load=(owner,name) => { calls.push({owner,name});return new Promise((resolve,reject)=>controls.push({resolve,reject})); };
  context.load=load;
  try { cache=runInContext('new FreshCache(load)',context,{timeout:500}); }
  finally { delete context.load; }
}
const flush = () => new Promise(resolve=>setImmediate(resolve));
async function dispatch(p) {
  switch(p.op) {
    case 'reset':reset();return true;
    case 'start': {
      if(jobs.has(p.job))throw new Error('duplicate job');
      const promise=Promise.resolve().then(()=>invoke('refresh',[p.owner,p.name]));
      jobs.set(p.job,promise.then(value=>({ok:true,value}),()=>({ok:false})));
      await flush();return true;
    }
    case 'read': { const value=invoke('read',[p.owner,p.name]);return value===undefined?{present:false}:{present:true,value}; }
    case 'invalidate':invoke('invalidate',[p.owner,p.name]);return true;
    case 'calls':return calls;
    case 'settle': {
      const c=controls[p.number];if(!c)throw new Error('unknown load');
      if(p.fail)c.reject(new Error('synthetic load failure'));else c.resolve(p.value);
      await flush();return true;
    }
    case 'wait':return await Promise.all(p.jobs.map(id=>{if(!jobs.has(id))throw new Error('unknown job');return jobs.get(id);}));
    default:throw new Error('unsupported operation');
  }
}
console.log('BMC_BENCH '+JSON.stringify({ready:true}));
createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',async line=>{
  let packet,timer;
  try {
    if(line.length>20000)throw new Error('oversized command');
    packet=JSON.parse(line);
    const value=await Promise.race([dispatch(packet),new Promise((_,reject)=>{
      timer=setTimeout(()=>reject(new Error('operation deadline')),2000);
    })]);
    console.log('BMC_BENCH '+JSON.stringify({id:packet.id,ok:true,value}));
  }catch(error){console.log('BMC_BENCH '+JSON.stringify({id:packet?.id,ok:false,error:String(error.message).slice(0,200)}));}
  finally { clearTimeout(timer); }
});
