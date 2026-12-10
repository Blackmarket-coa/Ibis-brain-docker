// Parse approved candidate bytes only. Never link/evaluate candidate code or print raw errors.
import { readFileSync } from 'node:fs';
import { SourceTextModule } from 'node:vm';
import { spawnSync } from 'node:child_process';
const source = readFileSync('/candidate/fresh-cache.mjs', 'utf8');
let result = { syntax_valid: true, category: 'none', line: null };
try {
  new SourceTextModule(source, { identifier: 'candidate.mjs' });
} catch (error) {
  if (!(error instanceof SyntaxError)) process.exit(2);
  const message = error.message;
  const duplicate = /^Identifier '[A-Za-z_$][A-Za-z0-9_$]{0,79}' has already been declared$/.test(message);
  // --check parses stdin as a module without evaluating it; only retain its fixed line header.
  const check = spawnSync(process.execPath, ['--check', '--input-type=module'],
    { input: source, encoding: 'utf8', timeout: 2000, maxBuffer: 8192 });
  if (check.error || check.signal || check.status !== 1) process.exit(2);
  const match = /^\[stdin\]:(\d+)$/m.exec(check.stderr);
  const line = match ? Number(match[1]) : null;
  result = { syntax_valid: false, category: duplicate ? 'duplicate_binding' : 'syntax_error',
    line: Number.isSafeInteger(line) && line > 0 && line <= source.split('\n').length ? line : null };
}
console.log(JSON.stringify(result));
