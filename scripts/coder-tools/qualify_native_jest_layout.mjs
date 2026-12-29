/* Owner-only disposable install qualification. */
import fs from "node:fs";
import { prepareLayout } from "./qualify_native_layout.mjs";
import { runtime } from "./autonomous_original_jest.mjs";

try {
  const project="/ibis-native-backend-jest",phase=process.argv[2];
  if(process.argv.length!==3||!["prepare","after-cleanup"].includes(phase))throw Error("invalid qualification phase");
  const versions=JSON.parse(fs.readFileSync("/ibis-build/runtime-versions.json","utf8"));
  if(phase==="prepare")console.log("Prepared readable local backend dependency layout ("+prepareLayout(project)+" entries).");
  runtime(versions,project);
  console.log("Exact locked Jest/SWC layout "+phase+" passed.");
} catch {
  console.error("Backend Jest dependency layout or exact version gate deferred.");
  process.exitCode=1;
}
