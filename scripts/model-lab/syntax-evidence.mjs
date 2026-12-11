// Trusted parse-only worker. Candidate code is never linked, evaluated or used as an error object.
import { readFileSync } from 'node:fs';
import { SourceTextModule } from 'node:vm';
import { spawnSync } from 'node:child_process';
const source = readFileSync('/candidate/fresh-cache.mjs', 'utf8');
if (Buffer.byteLength(source, 'utf8') > 4000) process.exit(2);
let result = { syntax_valid: true, category: 'none', line: null, identifier: null };
try {
  new SourceTextModule(source, { identifier: 'candidate.mjs' });
} catch (error) {
  if (!(error instanceof SyntaxError)) process.exit(2);
  const duplicate = /^Identifier '([A-Za-z_$][A-Za-z0-9_$]{0,79})' has already been declared$/.exec(error.message);
  const check = spawnSync(process.execPath, ['--check', '--input-type=module'],
    { input: source, encoding: 'utf8', timeout: 2000, maxBuffer: 8192 });
  if (check.error || check.signal || check.status !== 1) process.exit(2);
  const match = /^\[stdin\]:(\d+)$/m.exec(check.stderr);
  const line = match ? Number(match[1]) : null;
  result = { syntax_valid: false, category: duplicate ? 'duplicate_binding' : 'syntax_error',
    line: Number.isSafeInteger(line) && line > 0 && line <= source.split('\n').length ? line : null,
    identifier: duplicate && source.includes(duplicate[1]) ? duplicate[1] : null };
}
console.log(JSON.stringify(result));
