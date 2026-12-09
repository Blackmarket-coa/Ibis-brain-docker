import copy
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest
from unittest.mock import patch

import qualify_coder_next as q


def reply(content='{"status":"READY"}', finish="stop", tokens=7):
    return {"status": 200, "body": {"choices": [{"finish_reason": finish,
        "message": {"role": "assistant", "content": content}}],
        "usage": {"completion_tokens": tokens, "prompt_tokens": 12}}}


class FakeSession:
    def __init__(self, work):
        self.work = work
        self.creates = []
        self.guards = 0

    def guard(self):
        self.guards += 1

    def create(self, suffix, image, options, command, **kwargs):
        self.creates.append((suffix, image, options, command, kwargs))
        return suffix + "-id"


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def report(self):
        return {"stage": "coder-next-acquisition-67", "passed": True,
                "models_evaluated": False, "model_qualified": False,
                "services_changed": False, "repo": q.acquisition.REPO,
                "revision": q.acquisition.REVISION, "quantization": "Q4_K_M",
                "artifacts": [{k: s[k] for k in ("name", "size", "sha256")}
                              for s in q.acquisition.artifacts()]}

    def receipt(self, value):
        p = self.root / q.ACQUISITION_PATH
        p.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps(value).encode()
        p.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def test_exact_owner_receipt_hash_and_fields_required_before_model_reads(self):
        sha = self.receipt(self.report())
        with patch.object(q, "ACQUISITION_SHA", sha):
            self.assertTrue(q.read_acquisition(self.root)["passed"])
            self.receipt({**self.report(), "passed": False})
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                q.read_acquisition(self.root)
        for change in ({"passed": 1}, {"models_evaluated": True},
                       {"model_qualified": True}, {"services_changed": True},
                       {"revision": "different"}, {"artifacts": []}):
            sha = self.receipt({**self.report(), **change})
            with patch.object(q, "ACQUISITION_SHA", sha):
                with self.assertRaisesRegex(ValueError, "fields"):
                    q.read_acquisition(self.root)

    def test_model_directory_rejects_partial_extra_symlink_and_changed_bytes(self):
        directory = self.root / "models" / q.acquisition.QUANT
        directory.mkdir(parents=True)
        data = b"tiny immutable shard"
        spec = {"name": "part.gguf", "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        source = directory / spec["name"]
        source.write_bytes(data)
        with patch.object(q.acquisition, "artifacts", return_value=[spec]):
            self.assertEqual(q.verify_model(self.root, lambda: None), directory)
            extra = directory / "unexpected.part"
            extra.touch()
            with self.assertRaises(ValueError):
                q.verify_model(self.root, lambda: None)
            extra.unlink()
            source.write_bytes(b"x" * len(data))
            with self.assertRaisesRegex(ValueError, "digest"):
                q.verify_model(self.root, lambda: None)
            source.unlink()
            source.symlink_to(self.root / "outside")
            with self.assertRaises(ValueError):
                q.verify_model(self.root, lambda: None)

    def test_image_inspection_requires_local_exact_digest_revision_and_architecture(self):
        def rows(*args):
            return json.dumps([{"Id": "sha256:" + "1" * 64, "Architecture": "amd64",
                "RepoDigests": [args[-1]], "Config": {"Labels": {
                    "org.opencontainers.image.revision": q.ENGINE_REVISION}}}])
        self.assertEqual(set(q.verify_images(rows)), {"engine", "http_client"})
        for field, value in (("Architecture", "arm64"), ("RepoDigests", []),
                             ("Config", {"Labels": {}})):
            def wrong(*args):
                row = json.loads(rows(*args))[0]
                row[field] = value
                return json.dumps([row])
            with self.assertRaises(ValueError):
                q.verify_images(wrong)

    def test_packet_has_one_synthetic_chat_and_no_source_or_tool_access(self):
        packet = q.packet()
        self.assertEqual(packet["max_tokens"], 32)
        self.assertEqual(packet["temperature"], 0)
        self.assertEqual(packet["seed"], 1)
        self.assertEqual(len(packet["messages"]), 1)
        self.assertNotIn("tools", packet)
        self.assertEqual(packet["response_format"]["type"], "json_schema")

    def test_native_node_transport_preserves_unicode_post_body_and_bounds_oversized_response(self):
        seen = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"])) if self.headers.get("Content-Length") else b""
                # The Node client streams stdin using chunked encoding.
                if self.headers.get("Transfer-Encoding") == "chunked":
                    chunks = []
                    while True:
                        length = int(self.rfile.readline().strip(), 16)
                        if not length:
                            self.rfile.readline()
                            break
                        chunks.append(self.rfile.read(length))
                        self.rfile.read(2)
                    body = b"".join(chunks)
                seen.append(json.loads(body))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(reply()["body"]).encode())
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                body = json.dumps({"chat_template": "π 世界"}, ensure_ascii=False).encode()
                if self.path == "/large":
                    body = b"x" * 270000
                try:
                    for i in range(0, len(body), 5):
                        self.wfile.write(body[i:i+5])
                except (BrokenPipeError, ConnectionResetError):
                    pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            script = q.HTTP.replace("port:8080", f"port:{server.server_port}")
            def call(path, data=""):
                result = subprocess.run(["node", "-e", script, path], input=data,
                                        capture_output=True, text=True, check=True, timeout=10)
                return json.loads(result.stdout)
            self.assertEqual(call("/props")["body"]["chat_template"], "π 世界")
            q.verify_response(call("/v1/chat/completions", json.dumps(q.packet())))
            self.assertEqual(seen, [q.packet()])
            self.assertEqual(call("/large"), {"status": 0, "body": {}})
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_success_requires_complete_exact_schema_reply_with_real_bounded_tokens(self):
        self.assertEqual(q.verify_response(reply())["completion_tokens"], 7)
        bad = [reply(finish="length"), reply(content='{"status":"NO"}'),
               reply(content='{"status":"READY","extra":1}'), reply(tokens=0),
               reply(tokens=True), reply(tokens=33), {"status": 500, "body": {}}]
        for value in bad:
            with self.assertRaises(ValueError):
                q.verify_response(value)

    def run_smoke(self, response=reply(), health=200, template="template", running=True):
        session, record, calls = FakeSession(self.root), {}, []
        def docker(*args):
            return json.dumps([{"State": {"Running": running}}]) if args[0] == "inspect" else ""
        def http(s, c, path, label, body=None):
            calls.append(path)
            return ({"status": health, "body": {"status": "ok"}} if path == "/health"
                    else {"status": 200, "body": {"chat_template": template}} if path == "/props"
                    else copy.deepcopy(response))
        ticks = iter((0, 601, 602))
        q.smoke(session, self.root, record, docker=docker, http=http,
                clock=lambda: next(ticks), sleep=lambda _: None)
        return session, record, calls

    def test_one_chat_smoke_is_distinct_from_model_quality_and_has_narrow_mounts(self):
        session, record, calls = self.run_smoke()
        self.assertEqual(calls.count("/v1/chat/completions"), 1)
        self.assertTrue(record["compatibility_smoke_passed"])
        self.assertEqual(record["chat_smoke_requests"], 1)
        self.assertEqual(session.creates[0][4]["mounts"], {"/models": (str(self.root), False)})
        self.assertEqual(session.creates[0][4]["memory"], 96 * 1024**3)
        self.assertIsNone(session.creates[0][4]["cpus"])
        self.assertEqual(session.creates[1][4]["network"], "container:engine-id")
        self.assertNotIn("--publish", str(session.creates))
        self.assertIn("--jinja", session.creates[0][3])
        self.assertNotIn("-hf", str(session.creates))

    def test_load_failure_timeout_template_failure_and_chat_failure_get_no_second_chat(self):
        with self.assertRaisesRegex(ValueError, "exited"):
            self.run_smoke(running=False)
        with self.assertRaises(TimeoutError):
            self.run_smoke(health=503)
        with self.assertRaisesRegex(ValueError, "template"):
            self.run_smoke(template="")
        with self.assertRaises(ValueError):
            self.run_smoke(response=reply(finish="length"))

    def prepare_main(self):
        for path in ("models", "coder-tools", "fbm-coder-19"):
            (self.root / path).mkdir(exist_ok=True)

    def main_with(self, *, fail_smoke=False, fail_cleanup=False):
        self.prepare_main()
        class Session(FakeSession):
            def __init__(self, base, work, **kwargs):
                super().__init__(work)
            def close(self):
                if fail_cleanup:
                    raise ValueError("cleanup failed")
        def smoke(session, directory, report):
            report.update(models_evaluated=True, chat_smoke_requests=1)
            if fail_smoke:
                raise ValueError("smoke failed")
            report["compatibility_smoke_passed"] = True
        with patch("sys.argv", ["qualify", "--base", str(self.root)]), \
             patch.object(q.acquisition, "guard"), patch.object(q, "read_acquisition"), \
             patch.object(q, "verify_images", return_value={}), \
             patch.object(q, "verify_model", return_value=self.root), \
             patch.object(q, "memory_available", return_value=200 * 1024**3), \
             patch.object(q.isolation, "Session", Session), patch.object(q, "smoke", side_effect=smoke):
            q.main()

    def test_main_native_receipt_keeps_model_unqualified_and_never_enables_worker(self):
        self.main_with()
        receipt = json.loads(next((self.root / "coder-tools").glob("*/manifest.json")).read_text())
        self.assertTrue(receipt["passed"])
        self.assertFalse(receipt["model_qualified"])
        self.assertFalse(receipt["automatic_coding_enabled"])
        self.assertFalse(receipt["production_services_changed"])
        self.assertTrue(receipt["owned_containers_cleaned"])
        with self.assertRaises(FileExistsError):
            self.main_with()

    def test_failed_smoke_persists_receipt_and_spent_marker_without_retry(self):
        with self.assertRaises(SystemExit):
            self.main_with(fail_smoke=True)
        receipt = json.loads(next((self.root / "coder-tools").glob("*/manifest.json")).read_text())
        self.assertFalse(receipt["passed"])
        self.assertTrue(receipt["owned_containers_cleaned"])
        self.assertEqual(receipt["chat_smoke_requests"], 1)
        with self.assertRaises(FileExistsError):
            self.main_with()

    def test_cleanup_failure_invalidates_successful_smoke(self):
        with self.assertRaises(SystemExit):
            self.main_with(fail_cleanup=True)
        receipt = json.loads(next((self.root / "coder-tools").glob("*/manifest.json")).read_text())
        self.assertTrue(receipt["compatibility_smoke_passed"])
        self.assertFalse(receipt["owned_containers_cleaned"])
        self.assertFalse(receipt["passed"])


if __name__ == "__main__":
    unittest.main()
