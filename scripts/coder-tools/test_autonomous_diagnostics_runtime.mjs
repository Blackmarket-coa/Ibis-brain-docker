import assert from "node:assert/strict";
import {runCompiled as legacy} from "./autonomous_test.mjs";
import {runCompiled as diagnostic} from "./autonomous_test_diagnostics.mjs";

function compare(code, row, imports=[]){
  const spec={cases:[{id:"test",export:"f",args:[],...row}]};
  const actual=diagnostic(code,imports,spec);
  assert.deepEqual({surface:actual.surface,checks:actual.checks},legacy(code,imports,spec));
  return actual.diagnostics.test;
}
function observation(code, row, kind, preview, imports=[]){
  const d=compare(code,row,imports);
  assert.equal(d.outcome,kind);
  assert.equal(d.preview_omitted,false);
  assert.deepEqual(d.preview_json===null?undefined:JSON.parse(d.preview_json),preview);
  return d;
}
observation("exports.f=()=>({ok:false})",{expected:{return:{ok:true}}},"return",{ok:false});
observation("exports.f=()=>true",{expected:{return:true}},"return",true);
const thrown=observation('exports.f=()=>{throw new TypeError("private message")}',{expected:{return:1}},"throws","TypeError");
assert.ok(!JSON.stringify(thrown).includes("private message"));
observation("exports.f=()=>undefined",{expected:{return:null}},"undefined",undefined);
observation("exports.g=()=>1",{expected:{return:1},new_export:true},"missing_export",undefined);
observation("exports.f=()=>({nested:{x:2}})",{expected:{at:["nested","x"],equals:1}},"projection",2);
observation("exports.f=()=>({nested:{}})",{expected:{at:["nested","x"],equals:1}},"projection_missing",undefined);
observation('exports.f=()=>"visible text"',{expected:{textIncludes:"other"}},"text","visible text");
const large=compare('exports.f=()=>"x".repeat(5000)',{expected:{return:"short"}});
assert.equal(large.outcome,"return");
assert.equal(large.preview_json,null);
assert.equal(large.preview_omitted,true);
const called=compare('const api=require("data");exports.f=n=>{api.send(n);api.send(n+1);return true}',{args:[2],
  expected:{call:{module:"data",member:"send",args:[2],count:1}},mocks:{data:{send:{return:null}}}},["data"]);
assert.equal(called.call_count,2);
assert.equal(called.matching_call_count,1);
assert.throws(()=>diagnostic('const api=require("data");exports.f=()=>api.send()',["data"],{
  cases:[{id:"red",export:"f",args:[],mocks:{data:{}},expected:{throws:"Error"}}]
}),/incomplete function fixture/);
