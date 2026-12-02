import { strict as assert } from "node:assert"
import { spawnSync } from "node:child_process"
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { dirname, join } from "node:path"
import { test } from "node:test"

test("invalid iOS version fields leave both project files unchanged", (t) => {
  const root = mkdtempSync(join(tmpdir(), "fbm-version-"))
  t.after(() => rmSync(root, { recursive: true, force: true }))

  const cli = join(root, "scripts/set-version.mjs")
  const gradle = join(root, "android/app/build.gradle")
  const ios = join(root, "ios/App/App.xcodeproj/project.pbxproj")
  for (const path of [cli, gradle, ios]) {
    mkdirSync(dirname(path), { recursive: true })
  }
  copyFileSync(new URL("../scripts/set-version.mjs", import.meta.url), cli)
  writeFileSync(gradle, 'versionName "1.0.0"\nversionCode 1\n')
  writeFileSync(ios, "MARKETING_VERSION = 1.0.0;\n")
  const androidBefore = readFileSync(gradle)
  const iosBefore = readFileSync(ios)

  const run = spawnSync(process.execPath, [cli, "2.3.4", "7"], {
    encoding: "utf8",
    timeout: 5000,
  })
  assert.ifError(run.error)
  assert.equal(run.status, 1)
  assert.match(run.stderr, /expected matching MARKETING_VERSION\/CURRENT_PROJECT_VERSION/)
  assert.deepEqual(readFileSync(gradle), androidBefore, "Android changed after iOS validation failed")
  assert.deepEqual(readFileSync(ios), iosBefore, "iOS changed after validation failed")
})
