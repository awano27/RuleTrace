"""Build the optional Windows x64 companion offline with a pinned local SDK."""
import argparse
from hashlib import sha256
import io
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build import ROOT, OUT, BUILD_VERSION, build
from package import pack, project_guides

SDK_SHA256 = "a570cb0767db31c525040c4f889aa32cedbd71ff92d5fc2e0e98b85f9530d44b"
SDK_FILES = {
    "Microsoft.Web.WebView2.Core.dll": "lib/net462/Microsoft.Web.WebView2.Core.dll",
    "Microsoft.Web.WebView2.WinForms.dll": "lib/net462/Microsoft.Web.WebView2.WinForms.dll",
    "WebView2Loader.dll": "runtimes/win-x64/native/WebView2Loader.dll",
    "WebView2-LICENSE.txt": "LICENSE.txt",
    "WebView2-NOTICE.txt": "NOTICE.txt",
}


def compile_host(destination, test):
    framework = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319"
    references = [framework / "WPF" / (name + ".dll") for name in
                  ("UIAutomationClient", "UIAutomationTypes", "WindowsBase")]
    references += [destination / name for name in SDK_FILES if name.startswith("Microsoft.")]
    references += ["System.Windows.Forms.dll", "System.Drawing.dll"]
    common = [framework / "csc.exe", "/nologo", "/utf8output", "/codepage:65001", "/platform:x64",
              "/optimize+", "/warnaserror+", "/reference:System.Security.dll",
              "/reference:System.Web.Extensions.dll", f"/resource:{HERE.parent / 'privacy.json'},privacy.json"]
    version = destination / "Build.cs"
    version.write_text(f'namespace RuleTrace {{ internal static class Build {{ '
                       f'internal const string Version = "{BUILD_VERSION}"; }} }}\n', "utf-8")
    server = destination / "RuleTrace-MCP.exe"
    server_sources = [HERE / "ProjectData.cs", HERE / "Mcp.cs", version]
    subprocess.run(common + ["/target:exe", f"/out:{server}", *server_sources], check=True)
    args = common + [f"/resource:{OUT},RuleTrace.html",
            *[f"/reference:{path}" for path in references]]
    sources = [HERE / "Capture.cs", HERE / "Host.cs", HERE / "ProjectData.cs", HERE / "ProjectWriter.cs"]
    if test:
        checks = destination / "WindowsChecks.exe"
        subprocess.run(args + ["/target:exe", "/main:RuleTrace.WindowsChecks", f"/out:{checks}",
                               *sources, ROOT / "tests/WindowsChecks.cs"], check=True)
        subprocess.run([checks], cwd=destination, check=True, timeout=90)
        driver = destination / "ProjectDriver.exe"
        subprocess.run(common + ["/target:exe", "/main:RuleTrace.ProjectDriver", f"/out:{driver}",
                                 *server_sources, HERE / "ProjectWriter.cs", ROOT / "tests/ProjectDriver.cs"],
                       check=True)
        subprocess.run([sys.executable, "-B", ROOT / "tests/project_mcp.py", destination],
                       check=True, timeout=120)
    exe = destination / "RuleTrace.exe"
    subprocess.run(args + ["/target:winexe", f"/out:{exe}", *sources], check=True)
    return exe, server


def package(sdk, destination, test):
    payload = sdk.read_bytes()
    if sha256(payload).hexdigest() != SDK_SHA256:
        raise ValueError("Expected Microsoft.Web.WebView2 1.0.4443.33 (SHA-256 mismatch)")
    destination.mkdir(parents=True, exist_ok=False)
    build()
    with ZipFile(io.BytesIO(payload)) as archive:
        for name, path in SDK_FILES.items():
            (destination / name).write_bytes(archive.read(path))
    exe, server = compile_host(destination, test)
    files = {name: (destination / name).read_bytes() for name in SDK_FILES}
    files.update(project_guides())
    files.update({exe.name: exe.read_bytes(), server.name: server.read_bytes(), OUT.name: OUT.read_bytes(),
                  "LICENSE": (ROOT / "LICENSE").read_bytes(),
                  "00-START.txt": (HERE / "START.txt").read_bytes()})
    pack(destination / f"RuleTrace-Windows-x64-v{BUILD_VERSION}.zip", files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdk", required=True, type=Path, help="Local WebView2 .nupkg")
    parser.add_argument("--test", action="store_true", help="Run synthetic Windows checks before packaging")
    parser.add_argument("output", type=Path, help="New directory (will not overwrite an existing one)")
    options = parser.parse_args()
    package(options.sdk, options.output.resolve(), options.test)
