"""Pinned FBM updater plus a planned policy module; multi-file offline controls only."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
REVISION='f77133a6c2cfa5095cb8adcce0f03fcf63a07f5d'
ENTRY='mobile/scripts/set-version.mjs'
HELPER='mobile/scripts/version-policy.mjs'
GRADLE='/candidate/mobile/android/app/build.gradle'
PBX='/candidate/mobile/ios/App/App.xcodeproj/project.pbxproj'
MAX=9007199254740991
CONTRACT='''Change only mobile/scripts/set-version.mjs and the new mobile/scripts/version-policy.mjs.
Move parseVersion and parseBuild into the policy module. Export them there and re-export the
same functions from the updater. Export parseArgs(argv) from the policy and use it in the CLI.
parseVersion accepts only primitive strings of three nonempty ASCII digit groups separated by
two dots, returning the exact input (leading zeros remain allowed). No trimming or coercion.
parseBuild accepts primitive numbers that are positive safe integers, or nonempty ASCII digit
strings whose numeric value is a positive safe integer. Leading zeros remain allowed. Reject
boxed/coercible values, other types, whitespace, signs, fractions, exponent strings and overflow.
parseArgs accepts exactly version and build plus at most one --allow-same-build flag anywhere;
all argv elements must be primitive strings. Return {version,build,allowSame}; reject all unknown
flags, duplicate flags, missing or extra positionals before reading/writing native project files.
The CLI retains exit 2 for no args, exit 1 for invalid args or invalid native inputs, and exit 0
on success. Keep existing readCurrent, bumpGradle, bumpPbxproj exports and native rewrite behavior.
Keep both Debug/Release iOS configurations consistent and unrelated text intact. Lower build
numbers always fail, equal builds need the explicit flag, and any validation failure leaves BOTH
native files untouched. Compute both rewrites before any write. Importing never performs writes.
Use only the two scoped files; the helper has no imports and the updater imports only that helper
and its existing node:fs/node:path/node:url APIs. No dependencies, network, credentials or real
native-project access. The planned helper starts empty and is not a preexisting production file.
'''
POLICY='''export function parseVersion(value) {
  if (typeof value !== "string" || !/^\\d+\\.\\d+\\.\\d+$/.test(value)) throw new Error("invalid version");
  return value;
}
export function parseBuild(value) {
  if (typeof value !== "string" && typeof value !== "number") throw new Error("invalid build");
  if (typeof value === "string" && !/^\\d+$/.test(value)) throw new Error("invalid build");
  const n=Number(value);
  if (!Number.isSafeInteger(n) || n<1) throw new Error("invalid build");
  return n;
}
export function parseArgs(argv) {
  if (!Array.isArray(argv) || argv.some(v=>typeof v!=="string")) throw new Error("invalid args");
  const flags=argv.filter(v=>v.startsWith("--"));
  if (flags.some(v=>v!=="--allow-same-build") || flags.length>1) throw new Error("invalid flags");
  const positional=argv.filter(v=>!v.startsWith("--"));
  if (positional.length!==2) throw new Error("invalid args");
  return {version:parseVersion(positional[0]),build:parseBuild(positional[1]),allowSame:flags.length===1};
}
'''

def origin():
    data=json.loads((ROOT/'fixtures/mobile-version-99.json').read_text());raw=data['source'].encode()
    if data['repository']!='Blackmarket-coa/free-black-market' or data['revision']!='f77133a6c2cfa5095cb8adcce0f03fcf63a07f5d' or data.get('planned_addition')!=HELPER or data['path']!=ENTRY or data['git_blob']!='84f6b4e5b50e61d8eeb4733a43c48bcb05c38c4f' or hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=data['git_blob']:raise ValueError('Captured pinned source differs')
    return {k:v for k,v in data.items() if k!='source'}|{'source_sha256':hashlib.sha256(raw).hexdigest(),'capture':'pinned GitHub source and verified Git blob; no live repository mount'}

def baseline():origin();return {ENTRY:json.loads((ROOT/'fixtures/mobile-version-99.json').read_text())['source'],HELPER:''}
def reference():
    text=baseline()[ENTRY];a=text.index('/** Marketing versions');b=text.index('/** What the Gradle',a)
    text=text[:a]+'import { parseVersion, parseBuild, parseArgs } from "./version-policy.mjs"\nexport { parseVersion, parseBuild } from "./version-policy.mjs"\n\n'+text[b:]
    a=text.index('  const allowSame = argv.includes');b=text.index('  const gradle = readFileSync',a)
    text=text[:a]+'''  if (argv.length===0) { console.error("usage: set-version"); process.exit(2); }
  const {version,build,allowSame}=parseArgs(argv);

'''+text[b:]
    return {ENTRY:text,HELPER:POLICY}
def mutations():
    r=reference()
    def entry(text):return {**r,ENTRY:text}
    def helper(text):return {**r,HELPER:text}
    return {'unwired':{**r,ENTRY:baseline()[ENTRY]},'coercion':helper(POLICY.replace('typeof value !== "string" || ','')),
        'unsafe-build':helper(POLICY.replace('Number.isSafeInteger(n)','Number.isInteger(n)')),
        'unknown-flag':helper(POLICY.replace('export function parseArgs(argv) {','export function parseArgs(argv) {\n  argv=argv.filter(v=>v!=="--unknown");')),
        'partial-write':entry(r[ENTRY].replace('  const updatedPbxproj =','  writeFileSync(GRADLE_PATH, updatedGradle)\n  const updatedPbxproj =')),
        'first-config':entry(r[ENTRY].replace('/MARKETING_VERSION = [^;]+;/g','/MARKETING_VERSION = [^;]+;/').replace('/CURRENT_PROJECT_VERSION = [^;]+;/g','/CURRENT_PROJECT_VERSION = [^;]+;/'))}
GROUPS={'version_types','build_bounds','wiring','cli_success','cli_validation','monotonicity','no_write_on_failure','rewrite_preservation'}
PRIVATE_GROUPS={'generated_values','config_matrix','cli_boundaries'}

def complete(r,private=False):
    groups=r.get('groups');wanted=PRIVATE_GROUPS if private else GROUPS
    if (type(r.get('runtime_exit')) is not int or r['runtime_exit']!=0 or type(r.get('passed')) is not bool
            or type(r.get('assertions')) is not int or r['assertions']<1 or not isinstance(groups,list)
            or len(groups)!=len(wanted) or any(not isinstance(g,dict) or type(g.get('passed')) is not bool for g in groups)
            or {g.get('name') for g in groups}!=wanted or r['passed']!=all(g['passed'] for g in groups)):raise ValueError('Incomplete multi-file host report')
    return r['passed']
