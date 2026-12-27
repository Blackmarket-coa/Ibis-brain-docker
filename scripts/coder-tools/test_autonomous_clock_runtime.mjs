import assert from "node:assert/strict";
import {runCompiled} from "./autonomous_test_clock.mjs";

const at=1767225600000;
function run(code,globals,expected,args=[]){
  return runCompiled(code,[],{cases:[{id:"test",export:"f",args,globals,expected}]});
}
const clock=now_ms=>({clock:{now_ms}});
const now='const start=Date.now();exports.f=()=>[start,Date.now(),+new Date(),new Date().toISOString(),typeof Date()]';
assert.equal(run(now,clock(at),{return:[at,at,at,"2026-01-01T00:00:00.000Z","string"]}).checks.test,true);
assert.equal(run(now,clock(at+1000),{return:[at+1000,at+1000,at+1000,"2026-01-01T00:00:01.000Z","string"]}).checks.test,true);

// Date() ignores arguments as native Date() does. The wrapper and instance
// constructor agree, explicit arguments remain native, and subclassing works.
const native='exports.f=()=>{class Child extends Date{}; const d=new Date();const c=new Child();return [Date(123)===d.toString(),d instanceof Date,d.constructor===Date,Date.prototype.constructor.now(),Object.getOwnPropertyDescriptor(Date,"now").value(),c instanceof Child,c instanceof Date,+c,+new Date(0),+new Date("2020-01-01T00:00:00.000Z"),Date.parse("2020-01-01T00:00:00.000Z"),Date.UTC(2020,0,1),Number.isNaN(+new Date(undefined)),Date.length,Date.name]}';
assert.equal(run(native,clock(at),{return:[true,true,true,at,at,true,true,at,0,1577836800000,1577836800000,1577836800000,true,7,"Date"]}).checks.test,true);
assert.equal(run('exports.f=()=>[window.Date===Date,window.Date.now()]',{browser:true,...clock(at)},{return:[true,at]}).checks.test,true);
assert.equal(run('exports.f=()=>[typeof setTimeout,typeof performance,typeof process]',clock(at),{return:["undefined","undefined","undefined"]}).checks.test,true);
assert.equal(run('exports.f=()=> +new Date(123)',{}, {return:123}).checks.test,true);
for(const value of ([-8640000000000000,0,8640000000000000])){
  assert.equal(run('exports.f=()=>[Date.now(),+new Date()]',clock(value),{return:[value,value]}).checks.test,true);
}
for(const value of [null,[],{}, {now_ms:true},{now_ms:1.25},{now_ms:"0"},{now_ms:8640000000000001},{now_ms:-8640000000000001},{now_ms:0,advance_ms:1}]){
  assert.throws(()=>run('exports.f=()=>0',{clock:value},{return:0}),/bounded fixed clock fixture/);
}
// The same exported invocation with distinct frozen clocks exercises an
// exact boundary. The synthetic baseline fails only equality; no reference
// patch from an actual product task has been supplied.
const before='exports.f=end=>end>Date.now()';
const after='exports.f=end=>end>=Date.now()';
const cases=[
  {id:"boundary",export:"f",args:[at],globals:clock(at),expected:{return:true}},
  {id:"earlier",export:"f",args:[at],globals:clock(at-1),expected:{return:true}},
  {id:"later",export:"f",args:[at],globals:clock(at+1),expected:{return:false}}
];
const red=runCompiled(before,[],{cases});
const green=runCompiled(after,[],{cases});
assert.deepEqual(Object.values(red.checks),[false,true,true]);
assert.deepEqual(Object.values(green.checks),[true,true,true]);
assert.deepEqual(red.surface,green.surface);
