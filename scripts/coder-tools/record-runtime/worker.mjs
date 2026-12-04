// CODER-63: explicit ECMAScript profile and bounded enum-only exception diagnostics.
// Docker remains the security boundary. No Node/Web host APIs are injected.
import { createInterface } from 'node:readline';
import { readFileSync } from 'node:fs';
import { createContext, SourceTextModule, Script } from 'node:vm';

const PROFILE = 'bmc-record-ecmascript-v1';
const EXPECTED = {
  String:'function',Array:'function',Object:'function',Map:'function',Set:'function',RegExp:'function',
  Number:'function',Boolean:'function',JSON:'object',Math:'object',Uint8Array:'function',ArrayBuffer:'function',
  parseInt:'function',parseFloat:'function',decodeURIComponent:'function',encodeURIComponent:'function',
  Error:'function',TypeError:'function',RangeError:'function',ReferenceError:'function',URIError:'function',
  SyntaxError:'function',EvalError:'function',TextDecoder:'undefined',TextEncoder:'undefined',Buffer:'undefined',
  URL:'undefined',URLSearchParams:'undefined',fetch:'undefined',setTimeout:'undefined',setInterval:'undefined',
  process:'undefined',require:'undefined',global:'undefined',globalThis:'object',Function:'function',
  eval:'function',WebAssembly:'object',console:'object'
};

async function main() {
  const context = createContext({}, { codeGeneration:{strings:false,wasm:false} });
  const types = new Script('({' + Object.keys(EXPECTED).map(n => JSON.stringify(n)+':typeof '+n).join(',') + '})')
    .runInContext(context,{timeout:1000});
  const selfCheck = new Script(`(() => {
    try { decodeURIComponent('%FF'); return false; } catch(e) { if (!(e instanceof URIError)) return false; }
    return decodeURIComponent('%E2%82%AC') === '€' && new Uint8Array([65])[0] === 65;
  })()`).runInContext(context,{timeout:1000});
  console.log('BMC_BENCH '+JSON.stringify({event:'capabilities',profile:PROFILE,types,self_check:selfCheck}));
  if (!selfCheck || Object.keys(EXPECTED).some(n => types[n] !== EXPECTED[n])) {
    console.log('BMC_BENCH '+JSON.stringify({ready:false,error:'profile_mismatch'}));process.exitCode=78;return;
  }

  // Snapshot intrinsic references before candidate module evaluation. Never inspect
  // candidate-controlled name/message/stack/cause fields or stringify thrown values.
  const factory = new Script(`(() => {
    const getProto=Object.getPrototypeOf, create=Object.create, hasOwn=Object.hasOwn;
    const isArray=Array.isArray, from=Array.from, stringify=JSON.stringify;
    const prototypes=[[TypeError.prototype,'TypeError'],[RangeError.prototype,'RangeError'],
      [ReferenceError.prototype,'ReferenceError'],[URIError.prototype,'URIError'],
      [SyntaxError.prototype,'SyntaxError'],[EvalError.prototype,'EvalError'],[Error.prototype,'Error']];
    function category(error) {
      if (error===null || (typeof error!=='object' && typeof error!=='function')) return 'NonError';
      try {
        let current=getProto(error);
        for(let depth=0;current!==null && depth<8;depth++) {
          for(let n=0;n<prototypes.length;n++) if(current===prototypes[n][0]) return prototypes[n][1];
          current=getProto(current);
        }
      } catch {}
      return 'NonError';
    }
    function record(threw) { const result=create(null);result.threw=threw;return result; }
    function safe(value) {
      if(!isArray(value) || value.length>20001) return false;
      for(let n=0;n<value.length;n++) if(typeof value[n]!=='string') return false;
      return true;
    }
    return (parse,caller) => packet => {
      try {
        const invoke=() => {const fn=packet.caller?caller:parse;return hasOwn(packet,'delimiter')?fn(packet.text,packet.delimiter):fn(packet.text);};
        const first=invoke(), result=record(false);
        if(!safe(first)) result.valid=false;
        else if(packet.op==='parse') { result.valid=true;result.fields=from(first); }
        else {
          try { first.push('synthetic prior-output mutation'); } catch {}
          try { if(first.length>0) first[0]='synthetic prior-output mutation'; } catch {}
          const second=invoke();result.valid=safe(second);result.fresh=second!==first;
          result.fields=result.valid?from(second):null;
        }
        return stringify(result);
      } catch(error) {
        const result=record(true);result.exception_category=category(error);
        return stringify(result);
      }
    };
  })()`).runInContext(context,{timeout:1000});

  let parse,caller;
  try {
    const modules=new Map(['keys.mjs','inventory.mjs','reservations.mjs'].map(name =>
      [name,new SourceTextModule(readFileSync(process.argv[2]+'/'+name,'utf8'),{context,identifier:name})]));
    for(const module of modules.values()) if(module.status==='unlinked') await module.link(name => {
      if(!name.startsWith('./') || !modules.has(name.slice(2))) throw new Error('unapproved import');
      return modules.get(name.slice(2));
    });
    for(const module of modules.values()) await module.evaluate({timeout:1000});
    parse=modules.get('keys.mjs').namespace.parseRecord;caller=modules.get('reservations.mjs').namespace.parseVendorRow;
    if(typeof parse!=='function' || typeof caller!=='function') throw new Error('missing export');
  } catch {
    // Startup exceptions also omit arbitrary candidate text and source excerpts.
    console.log('BMC_BENCH '+JSON.stringify({ready:false,error:'initialization_failed'}));process.exitCode=65;return;
  }
  Object.defineProperty(context,'__bmcDispatch',{value:factory(parse,caller)});
  console.log('BMC_BENCH '+JSON.stringify({ready:true}));
  const lines=createInterface({input:process.stdin,crlfDelay:Infinity});
  lines.on('line',line => {
    let packet;
    try {
      if(line.length>20000) throw new Error('oversized command');
      packet=JSON.parse(line);
      if(!['parse','fresh'].includes(packet.op)) throw new Error('unsupported operation');
      const encoded=new Script('__bmcDispatch('+JSON.stringify(packet)+')').runInContext(context,{timeout:250});
      if(typeof encoded!=='string' || encoded.length>150000) throw new Error('invalid result');
      console.log('BMC_BENCH '+JSON.stringify({id:packet.id,ok:true,value:JSON.parse(encoded)}));
    } catch(error) {
      const timedOut=Object.getOwnPropertyDescriptor(error??{},'code')?.value==='ERR_SCRIPT_EXECUTION_TIMEOUT';
      console.log('BMC_BENCH '+JSON.stringify({id:packet?.id,ok:false,error:timedOut?'candidate_call_timeout':'protocol_operation_failed'}));
      if(timedOut) {lines.close();process.stdin.destroy();process.exitCode=124;}
    }
  });
}
await main();
