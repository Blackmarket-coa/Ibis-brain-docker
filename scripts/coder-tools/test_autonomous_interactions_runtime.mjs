import assert from "node:assert/strict";
import {runCompiled} from "./autonomous_test_interactions.mjs";

const url="https://fixture.invalid/data";
const code='const logger=require("logger");const log=logger.createLogger("fixture");exports.f=async()=>{const r=await fetch("https://fixture.invalid/data",{signal:AbortSignal.timeout(200)});log.info(r.status);return r.ok?await r.json():null}';
const mocks={logger:{createLogger:{return_object:{info:{return:null},level:{value:"info"}}}}};
function row(expected,extra={}){
  return {id:"case",export:"f",args:[],expected,mocks,globals:{fetch:[{url,status:200,body:{ok:true}}]},...extra};
}
function run(source,test,imports=["logger"]){
  return runCompiled(source,imports,{cases:[test]});
}
assert.equal(run(code,row({return:{ok:true}})).checks.case,true);
assert.equal(run(code,row({call:{module:"logger",member:"createLogger.info",args:[200],count:1}})).checks.case,true);
assert.equal(run(code,row({call:{module:"global.fetch",member:"request",args:["GET",url],count:1}})).checks.case,true);
assert.equal(run(code,row({return:null},{globals:{fetch:[{url,status:503,text:"unavailable"}]}})).checks.case,true);
assert.equal(run(code,row({throws:"TypeError"},{globals:{fetch:[{url,throws:"TypeError"}]}})).checks.case,true);
assert.equal(run(code,row({throws:"SyntaxError"},{globals:{fetch:[{url,status:200,text:"not-json"}]}})).checks.case,true);
const diagnostics=run(code,row({return:null})).diagnostics.case;
assert.equal(diagnostics.outcome,"return");
assert.deepEqual(JSON.parse(diagnostics.preview_json),{ok:true});
assert.throws(()=>run(code,row({throws:"Error"},{mocks:{logger:{createLogger:{return_object:{level:{value:"info"}}}}}})),/incomplete function fixture/);
assert.throws(()=>run(code.replace(url,"https://example.com/"),row({throws:"Error"})),/incomplete function fixture/);
assert.throws(()=>run(code.replace(url,"https://fixture.invalid/unknown"),row({throws:"Error"})),/incomplete function fixture/);
assert.throws(()=>run('exports.f=async()=>{try{await fetch("https://example.com/")}catch{return null}}',row({return:null},{mocks:{}}),[]),/incomplete function fixture/);
assert.throws(()=>run(code.replace("AbortSignal.timeout(200)","AbortSignal.timeout(2000000)"),row({throws:"Error"})),/incomplete function fixture/);
assert.throws(()=>run(code.replace("signal:AbortSignal.timeout(200)",'method:"POST"'),row({throws:"Error"})),/incomplete function fixture/);
