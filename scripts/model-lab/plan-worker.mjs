// Adapter only; host test vectors/oracles/reference are not mounted. Docker is the boundary.
import {readFileSync} from 'node:fs';
import {createInterface} from 'node:readline';
import {createContext,SourceTextModule,runInContext} from 'node:vm';
const context=createContext({}, {codeGeneration:{strings:false,wasm:false}});
// Capture trusted intrinsics before evaluating candidate code; observations serialize inside the timed call.
const observe=runInContext(`(() => {
  const parse=JSON.parse, stringify=JSON.stringify, isArray=Array.isArray, NativeError=Error;
  return (target, wire) => {
    const p=parse(wire), tasks=p.tasks, before=stringify(tasks);
    try {
      const first=target(tasks);
      if (!isArray(first) || first.some(x => typeof x !== 'string')) return stringify({threw:false,unchanged:stringify(tasks)===before,value:null});
      const value=parse(stringify(first));
      let fresh=true;
      if (p.fresh) {
        const second=target(tasks), saved=stringify(second);
        try { first.push('RETURN_MUTATION_SENTINEL'); } catch (_) { /* Fresh frozen arrays also satisfy independence. */ }
        fresh=first!==second && stringify(second)===saved && saved===stringify(value);
      }
      return stringify({threw:false,value,unchanged:stringify(tasks)===before,fresh});
    } catch (error) { return stringify({threw:error instanceof NativeError,unchanged:stringify(tasks)===before}); }
  };
})()`,context,{timeout:500});
const source=readFileSync(process.argv[2]+'/fresh-plan.mjs','utf8');
if(Buffer.byteLength(source)>4000)process.exit(2);
const module=new SourceTextModule(source,{context});
await module.link(()=>{throw new Error('Imports excluded');});
await module.evaluate({timeout:1000});
if(typeof module.namespace.planTasks!=='function')process.exit(2);
console.log('BMC_BENCH '+JSON.stringify({ready:true}));
createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',line=>{
  let packet;
  try {
    if(Buffer.byteLength(line)>20000)throw new Error('oversized');
    packet=JSON.parse(line);
    if(packet.op!=='plan')throw new Error('unsupported');
    context.observe=observe;context.target=module.namespace.planTasks;context.wire=JSON.stringify(packet);
    const serialized=runInContext('observe(target,wire)',context,{timeout:500});
    if(typeof serialized!=='string'||Buffer.byteLength(serialized)>20000)throw new Error('oversized result');
    console.log('BMC_BENCH '+JSON.stringify({id:packet.id,ok:true,value:JSON.parse(serialized)}));
  }catch(_){console.log('BMC_BENCH '+JSON.stringify({id:packet?.id,ok:false,error:'planner_call_failed'}));}
  finally {delete context.observe;delete context.target;delete context.wire;}
});
