"""Check Serena's explicit language-server Python requirement without downloads."""
import json
import subprocess
import sys


def verify_runtime(required, current, run=subprocess.check_output):
    expected = tuple(map(int, required.split(".")))
    if tuple(current[:2]) != expected:
        raise ValueError(f"Serena language servers require Python {required}; image uses {current[0]}.{current[1]}")
    executable = run(["uv", "python", "find", required, "--no-python-downloads"],
                     text=True, timeout=30).strip()
    observed = json.loads(run([executable, "-c", "import json,sys; print(json.dumps(list(sys.version_info[:2])))"],
                              text=True, timeout=30))
    if tuple(observed) != expected:
        raise ValueError("uv resolved an incompatible language-server interpreter")
    return {"required_python": required, "resolved_python": observed,
            "managed_downloads": False}


def installed_runtime():
    from solidlsp.dependency_provider import LanguageServerDependencyProviderUvx
    return verify_runtime(LanguageServerDependencyProviderUvx.DEFAULT_UVX_PYTHON_VERSION, sys.version_info)


if __name__ == "__main__":
    print(json.dumps(installed_runtime()))
