import assert from "node:assert/strict";
import {runCompiled as responses} from "./autonomous_test_responses.mjs";
import {runCompiled as clock} from "./autonomous_test_clock.mjs";
const runCompiled=process.argv[2]==="clock"?clock:responses;

function run(code,mocks,expected,args=[]){
  return runCompiled(code,["client"],{cases:[{id:"test",export:"f",args,mocks,expected}]});
}
const code='const client=require("client");exports.f=async()=>[await client.read({id:"b",size:2}),await client.read({id:"a",size:1})]';
const routing={client:{read:{by_args:[
  {args:[{size:1,id:"a"}],return:{name:"first"}},
  {args:[{size:2,id:"b"}],return:{name:"second"}}
]}}};
assert.equal(run(code,routing,{return:[{name:"second"},{name:"first"}]}).checks.test,true);
const trace={call_sequence:{module:"client",member:"read",args:[[{id:"b",size:2}],[{id:"a",size:1}]]}};
assert.equal(run(code,routing,trace).checks.test,true);
const reversed={call_sequence:{...trace.call_sequence,args:[...trace.call_sequence.args].reverse()}};
const mismatch=run(code,routing,reversed);
assert.equal(mismatch.checks.test,false);
assert.equal(mismatch.diagnostics.test.call_count,2);
assert.equal(mismatch.diagnostics.test.matching_call_count,0);
const repeated='const client=require("client");exports.f=async()=>{try{await client.read("same")}catch(e){}return await client.read("same")}';
const sequence={client:{read:{sequence:[{throws:"TypeError"},{return:{ok:true}}]}}};
assert.equal(run(repeated,sequence,{return:{ok:true}}).checks.test,true);
assert.equal(run(repeated,sequence,{return:{ok:true}}).checks.test,true); // fresh context
assert.throws(()=>run(repeated,{client:{read:{sequence:[{return:1}]}}},{throws:"Error"}),/incomplete function fixture/);
const catchUnknown='const client=require("client");exports.f=()=>{try{client.read("unlisted")}catch(e){return null}}';
assert.throws(()=>run(catchUnknown,routing,{return:null}),/incomplete function fixture/);
const nested='const c=require("client");const service=c.make();exports.f=()=>[service.read("x"),service.read("x")]';
assert.equal(run(nested,{client:{make:{return_object:{read:{sequence:[{return:1},{return:2}]}}}}},{return:[1,2]}).checks.test,true);
const simple='const client=require("client");exports.f=()=>client.read("x")';
assert.equal(run(simple,{client:{read:{return:3}}},{call:{module:"client",member:"read",args:["x"],count:1}}).checks.test,true);
assert.equal(run(simple,{client:{read:{throws:"RangeError"}}},{throws:"RangeError"}).checks.test,true);
assert.throws(()=>run(catchUnknown,{client:{read:{by_args:[{args:["unlisted"],return:1},{args:["unlisted"],return:2}]}}},{return:null}),/incomplete function fixture/);
const url="https://fixture.invalid/data";
const network={id:"test",export:"f",args:[],expected:{return:{ok:true}},globals:{fetch:[{url,status:200,body:{ok:true}}]}};
assert.equal(runCompiled('exports.f=async()=> (await fetch("https://fixture.invalid/data")).json()',[],{cases:[network]}).checks.test,true);
assert.throws(()=>runCompiled('exports.f=async()=>{try{await fetch("https://example.com/")}catch(e){return null}}',[],{cases:[{...network,expected:{return:null}}]}),/incomplete function fixture/);

// Prove a synthetic defect can actually be distinguished from its preservation
// controls with one frozen fixture, without changing the accepted export surface.
const baseline='const client=require("client");exports.f=ids=>ids.map(id=>client.read(id))';
const candidate=baseline.replace('ids.map','[...new Set(ids)].map');
const data={client:{read:{by_args:[{args:["a"],return:1},{args:["b"],return:2}]}}};
const cases=[
  {id:"red",export:"f",args:[["a","a","b"]],mocks:data,expected:{return:[1,2]}},
  {id:"preserve-empty",export:"f",args:[[]],mocks:data,expected:{return:[]}},
  {id:"preserve-distinct",export:"f",args:[["b","a"]],mocks:data,expected:{return:[2,1]}}
];
const red=runCompiled(baseline,["client"],{cases});
const green=runCompiled(candidate,["client"],{cases});
assert.deepEqual(Object.values(red.checks),[false,true,true]);
assert.deepEqual(Object.values(green.checks),[true,true,true]);
assert.deepEqual(red.surface,green.surface);
