// Run only a disposable fixture with a fake Docker CLI. No daemon socket or real project is mounted.
import {createInterface} from 'node:readline';
import {readFileSync,writeFileSync,mkdirSync,mkdtempSync,chmodSync,existsSync,readdirSync,statSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {join,resolve} from 'node:path';
if(!existsSync('/bin/bash')||existsSync('/var/run/docker.sock')||existsSync('/run/docker.sock'))process.exit(2);
const scratchBase=process.argv[3]??'/tmp';
if(!['/tmp','/shell-fixtures'].includes(scratchBase))process.exit(2);
const source=readFileSync(join(process.argv[2],'scripts/update_all.sh'),'utf8');
if(Buffer.byteLength(source)>4000)process.exit(2);
const hash=s=>createHash('sha256').update(s).digest('hex');
function tree(root) {
 const result={};let count=0;
 function walk(dir){for(const name of readdirSync(dir)){if(++count>64)throw new Error('oversized tree');const p=join(dir,name),s=statSync(p);if(s.isDirectory())walk(p);else {if(s.size>8192)throw new Error('oversized file');result[p.slice(root.length)]={hash:hash(readFileSync(p)),mode:s.mode&0o777};}}}
 walk(root);return JSON.stringify(result);
}
function run(p) {
 if(!Number.isInteger(p.build)||!Number.isInteger(p.up)||p.build<0||p.build>255||p.up<0||p.up>255||
    !['root','scripts','outside'].includes(p.where)||!['normal','spaces','metachar'].includes(p.name)||
    !Array.isArray(p.args)||p.args.length>4||p.args.some(s=>typeof s!=='string'||s.length>512))throw new Error('invalid fixture');
 const scratch=mkdtempSync(join(scratchBase,'ibis-update-')),names={normal:'project',spaces:'project with spaces',metachar:'project ; $(not-a-command) [x]'};
 const root=join(scratch,names[p.name]),scripts=join(root,'scripts'),outside=join(scratch,'outside'),bin=join(scratch,'bin'),trace=join(scratch,'trace.jsonl');
 for(const dir of [root,scripts,outside,bin])mkdirSync(dir,{recursive:true});
 const target=join(scripts,'update_all.sh');writeFileSync(target,source);writeFileSync(join(root,'compose.yml'),'# Inert fixture only. No daemon or real Compose configuration.\n');
 const stub=join(bin,'docker');
 const stubText='#!'+process.execPath+'\n'+`const fs=require('node:fs');const args=process.argv.slice(2);fs.appendFileSync(process.env.BMC_TRACE,JSON.stringify({args,cwd:process.cwd()})+'\\n');if(JSON.stringify(args)===JSON.stringify(['compose','build','--parallel']))process.exit(Number(process.env.BMC_BUILD));if(JSON.stringify(args)===JSON.stringify(['compose','up','-d']))process.exit(Number(process.env.BMC_UP));process.exit(99);\n`;
 writeFileSync(stub,stubText);chmodSync(stub,0o755);
 const before=tree(root);
 const result=spawnSync('/bin/bash',['--noprofile','--norc',target,...p.args],{
  cwd:p.where==='root'?root:p.where==='scripts'?scripts:outside,
  env:{PATH:bin+':/usr/local/bin:/usr/bin:/bin',HOME:outside,TMPDIR:scratch,LANG:'C',BMC_TRACE:trace,BMC_BUILD:String(p.build),BMC_UP:String(p.up)},
  encoding:'utf8',timeout:1500,maxBuffer:16384,killSignal:'SIGKILL'});
 const raw=existsSync(trace)?readFileSync(trace,'utf8'):'';if(Buffer.byteLength(raw)>16384)throw new Error('oversized trace');
 const calls=raw.trim()?raw.trim().split('\n').map(line=>{const c=JSON.parse(line);return {args:c.args,cwd_ok:resolve(c.cwd)===resolve(root)};}):[];
 return {completed:!result.error&&!result.signal&&Number.isInteger(result.status),status:result.status,calls,
  project_unchanged:tree(root)===before,mock_unchanged:hash(readFileSync(stub))===hash(stubText)};
}
console.log('BMC_BENCH '+JSON.stringify({ready:true}));
createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',line=>{let p;
 try{if(Buffer.byteLength(line)>20000)throw new Error('oversized');p=JSON.parse(line);if(p.op!=='run')throw new Error('unsupported');console.log('BMC_BENCH '+JSON.stringify({id:p.id,ok:true,value:run(p)}));}
 catch(_){console.log('BMC_BENCH '+JSON.stringify({id:p?.id,ok:false,error:'isolated_shell_fixture_failed'}));}
});
