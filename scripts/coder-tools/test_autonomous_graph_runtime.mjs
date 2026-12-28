import assert from "node:assert/strict";
import crypto from "node:crypto";
import {runGraph} from "./autonomous_test_graph.mjs";

const entry="backend/src/entry.ts", dep="backend/src/math.ts", leaf="backend/src/values.ts";
const modules={
 [entry]:{code:'const {double}=require("./math");const {createHash}=require("crypto");exports.f=x=>({value:double(x),digest:createHash("sha256").update(String(double(x))).digest("hex")});',
          imports:{"./math":dep,crypto:"@native/sha256"}},
 [dep]:{code:'const {factor}=require("./values");exports.double=x=>x*factor;',imports:{"./values":leaf}},
 [leaf]:{code:'exports.factor=2;',imports:{}}
};
const cases=[0,4,-4].map((n,i)=>({kind:"preserve",id:"case"+i,export:"f",args:[n],
 expected:{return:{value:n*2,digest:crypto.createHash("sha256").update(String(n*2)).digest("hex")}}}));
assert.deepEqual(runGraph(modules,entry,{preflight:true}).surface,["f"]);
assert.deepEqual(Object.values(runGraph(modules,entry,{cases}).checks),[true,true,true]);
const altered=structuredClone(modules);altered[leaf].code='exports.factor=3;';
assert.deepEqual(Object.values(runGraph(altered,entry,{cases}).checks),[true,false,false]);
const projection={...cases[1],expected:{at:["value"],equals:8}};
assert.equal(runGraph(modules,entry,{cases:[projection]}).checks[projection.id],true);
for(const bad of [
 'exports.f=()=>{try{require("fs")}catch{}return 1}',
 'const {createHash}=require("crypto");exports.f=()=>{try{createHash("sha512")}catch{}return 1}',
 'const {createHash}=require("crypto");exports.f=()=>{try{createHash("sha256").update("x").update("y")}catch{}return 1}',
 'const {createHash}=require("crypto");exports.f=()=>{try{createHash("sha256").copy()}catch{}return 1}'
]){
 const copy=structuredClone(modules);copy[entry].code=bad;
 assert.throws(()=>runGraph(copy,entry,{cases:[{...cases[0],expected:{return:1}}]}),/unsupported graph operation/);
}
const cycle=structuredClone(modules);cycle[leaf]={code:'require("./entry")',imports:{"./entry":entry}};
assert.throws(()=>runGraph(cycle,entry,{preflight:true}),/unsupported graph operation/);
assert.throws(()=>runGraph(modules,entry,{cases:[{...cases[0],mocks:{"./math":{}}}]}),/unmocked/);
// Per-case module caches are isolated. No process object or native loader.
const stateful=structuredClone(modules);stateful[leaf].code='let n=0;exports.next=()=>++n;';
stateful[entry].code='const {next}=require("./math");exports.f=x=>[next(),typeof process,typeof Buffer];';
stateful[dep].code='exports.next=require("./values").next;';
assert.deepEqual(Object.values(runGraph(stateful,entry,{cases:cases.map(c=>({...c,expected:{return:[1,"undefined","undefined"]}}))}).checks),[true,true,true]);
