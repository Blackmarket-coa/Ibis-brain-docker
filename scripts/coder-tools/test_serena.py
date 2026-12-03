import copy
import fcntl
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import install_serena as installer
import serena_probe as probe
import serena_runtime as runtime


class RuntimeTests(unittest.TestCase):
    def test_python312_is_rejected_before_language_server_downloads(self):
        run = MagicMock()
        with self.assertRaisesRegex(ValueError, "require Python 3.13"):
            runtime.verify_runtime("3.13", (3, 12, 9), run)
        run.assert_not_called()

    def test_python313_must_resolve_without_managed_downloads(self):
        run = MagicMock(side_effect=["/usr/local/bin/python3.13\n", "[3, 13]\n"])
        result = runtime.verify_runtime("3.13", (3, 13, 5), run)
        self.assertEqual(result["resolved_python"], [3, 13])
        self.assertFalse(result["managed_downloads"])
        self.assertEqual(run.call_args_list[0].args[0],
                         ["uv", "python", "find", "3.13", "--no-python-downloads"])

    def test_missing_or_incompatible_interpreter_stops_qualification(self):
        import subprocess
        for run in (MagicMock(side_effect=subprocess.CalledProcessError(1, "uv")),
                    MagicMock(side_effect=["/wrong/python", "[3, 12]"])):
            with self.assertRaises((subprocess.CalledProcessError, ValueError)):
                runtime.verify_runtime("3.13", (3, 13, 5), run)


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(TemporaryDirectory())
        self.root = Path(self.temp) / "project"
        self.root.mkdir()
        self.path = self.root / "pricing.py"
        self.path.write_text("def shipping_fee(quantity):\n    return quantity * 3\n")
        self.agent = MagicMock()
        self.agent.get_active_tool_names.return_value = list(probe.TOOLS)
        self.agent.execute_task.side_effect = lambda function, **kwargs: function()
        self.agent.get_tool_by_name.return_value.apply.return_value = json.dumps({"Function":["shipping_fee"]})
        self.gateway = probe.NavigationGateway(self.agent, self.root, ["pricing.py"])

    def test_approved_overview_is_bounded_and_read_only(self):
        result = self.gateway.call("get_symbols_overview", "pricing.py")
        self.assertEqual(result, {"Function":["shipping_fee"]})
        self.agent.get_tool_by_name.return_value.apply.assert_called_once_with(relative_path="pricing.py",depth=1,max_answer_chars=8000)

    def test_shell_edit_path_escape_and_invalid_arguments_stop_before_tool_use(self):
        for tool, path, name in (("execute_shell_command","pricing.py",None), ("replace_symbol_body","pricing.py",None),
                                  ("find_symbol","../private.py","secret"), ("find_symbol","/etc/passwd","root"),
                                  ("find_symbol","pricing.py","a; run()"), ("find_symbol",[],"a")):
            with self.assertRaises(ValueError):
                self.gateway.call(tool,path,name)
        self.agent.execute_task.assert_not_called()

    def test_changed_and_withdrawn_snapshots_stop_before_tool_use(self):
        self.path.write_text("changed source")
        with self.assertRaisesRegex(ValueError,"snapshot changed"):
            self.gateway.call("get_symbols_overview","pricing.py")
        self.gateway.active=False
        with self.assertRaisesRegex(ValueError,"withdrawn"):
            self.gateway.call("get_symbols_overview","pricing.py")
        self.agent.execute_task.assert_not_called()

    def test_symlink_replacement_stops_before_reading_unapproved_target(self):
        outside=Path(self.temp)/"private.py"
        outside.write_text("SYNTHETIC_EXCLUDED_CONTENT")
        self.path.unlink()
        self.path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError,"snapshot changed"):
            self.gateway.call("get_symbols_overview","pricing.py")
        self.agent.execute_task.assert_not_called()

    def test_unapproved_output_paths_and_oversized_results_are_rejected(self):
        for result in (json.dumps([{"relative_path":"../private.py"}]),json.dumps([{"relative_path":[]}]),json.dumps({"private.py":{}}), "a"*8001):
            self.agent.get_tool_by_name.return_value.apply.return_value=result
            with self.assertRaises(ValueError):
                self.gateway.call("get_symbols_overview","pricing.py")


class IsolationTests(unittest.TestCase):
    def info(self, work):
        return {"HostConfig":{"NetworkMode":"none","ReadonlyRootfs":True,"Memory":2*1024**3,
            "MemorySwap":2*1024**3,"NanoCpus":2*10**9,"PidsLimit":256,"CapDrop":["ALL"],
            "PortBindings":{},"SecurityOpt":["no-new-privileges","label=disable"]},
            "Config":{"User":f"{os.getuid()}:{os.getgid()}","Healthcheck":{"Test":["NONE"]}},
            "Mounts":[{"Destination":"/state","Source":str(work/"state"),"RW":True,"Type":"bind"},
                      {"Destination":"/results","Source":str(work/"results"),"RW":True,"Type":"bind"}]}

    def test_actual_container_profile_rejects_network_resource_and_mount_expansion(self):
        work=Path("/fixture")
        original=self.info(work)
        installer.verify_container(original,work)
        for field,value in (("NetworkMode","bridge"),("ReadonlyRootfs",False),("MemorySwap",4*1024**3),
                            ("NanoCpus",8*10**9),("CapDrop",[])):
            info=copy.deepcopy(original);info["HostConfig"][field]=value
            with self.assertRaises(ValueError):
                installer.verify_container(info,work)
        info=copy.deepcopy(original)
        info["Mounts"].append({"Destination":"/var/run/docker.sock","Source":"/var/run/docker.sock","RW":True,"Type":"bind"})
        with self.assertRaises(ValueError):
            installer.verify_container(info,work)

    def test_missing_language_or_changed_fixture_cannot_pass_receipt_checks(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/"receipt.json"
            results=[{"language":language,"tools":list(probe.TOOLS),"rejections":6,"source_unchanged":True,
                      "source_hashes":{p:installer.foundation.sha(s.encode()) for p,s in sources.items()}}
                     for language,sources in probe.SOURCES.items()]
            receipt={"serena":"2.1.0","models_evaluated":False,"worker_connected":False,"projects":results,
                     "runtime":{"required_python":"3.13","resolved_python":[3,13],"managed_downloads":False}}
            path.write_text(json.dumps(receipt));installer.verify_receipt(path)
            for changes in ({"worker_connected":True},{"projects":results[:1]}, {"serena":"other"}, {"runtime":None},
                            {"runtime":{"required_python":"3.13","resolved_python":[3,12],"managed_downloads":False}}):
                path.write_text(json.dumps({**receipt,**changes}))
                with self.assertRaises(ValueError):
                    installer.verify_receipt(path)
            altered=copy.deepcopy(receipt);altered["projects"][0]["source_hashes"]["pricing.py"]="changed"
            path.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                installer.verify_receipt(path)

    def test_competing_install_does_not_cleanup_the_active_owner(self):
        with TemporaryDirectory() as directory:
            base=Path(directory);root=base/"coder-tools";root.mkdir()
            previous=root/"foundation";previous.mkdir()
            (previous/"manifest.json").write_text(json.dumps({"stage":"tool-foundation","models_evaluated":False}))
            (root/"foundation-current.txt").write_text(str(previous))
            with (root/"serena-install.lock").open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                with patch.object(installer.foundation,"guard"),patch.object(installer.platform,"machine",return_value="x86_64"), \
                        patch("sys.argv",["installer","--base",str(base)]),patch.object(installer,"cleanup") as cleanup:
                    with self.assertRaises(BlockingIOError):
                        installer.main()
                    cleanup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
