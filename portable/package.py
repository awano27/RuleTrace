"""Build deterministic portable and workplace ZIPs. No uploads or downloads."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

from build import HERE, ROOT, OUT, BUILD_VERSION, build, acceptance_text, practice_files


def project_guides():
    files = {}
    for lang in ("ja", "en"):
        guide = f"05-project-check.{lang}.txt"
        files[guide] = (HERE / f"project-check.{lang}.txt").read_bytes()
        sheet = acceptance_text(lang).replace(f"../portable/project-check.{lang}.txt", guide)
        sheet = sheet.replace("[連携要件 第1版](copilot-app-integration.md)", "連携要件 第1版")
        files[f"06-acceptance.{lang}.md"] = sheet.encode("utf-8")
    files.update(practice_files())
    return files


def pack(destination, contents):
    with ZipFile(destination, "x") as archive:
        for name, payload in sorted(contents.items()):
            entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, payload, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(destination) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(contents)
        assert all(archive.read(name) == data for name, data in contents.items())
    print(hashlib.sha256(destination.read_bytes()).hexdigest(), destination.name)


def package(folder):
    folder.mkdir(parents=True, exist_ok=True)
    portable = folder / f"RuleTrace-Portable-v{BUILD_VERSION}.zip"
    company = folder / f"RuleTrace-Company-Check-v{BUILD_VERSION}.zip"
    if portable.exists() or company.exists():
        raise FileExistsError("Choose a new output directory. Existing archives are preserved.")
    build()
    base = {OUT.name: OUT.read_bytes(), **project_guides()}
    pack(portable, {**base, **{name: (ROOT / name).read_bytes() for name in
                             ("RuleTrace-Copilot.txt", "RuleTrace-Copilot.en.txt")}})
    kit = json.loads((HERE / "kit.json").read_text("utf-8"))
    files = dict(base)
    for lang in ("ja", "en"):
        files[f"00-START.{lang}.txt"] = (HERE / f"company-check.{lang}.txt").read_bytes()
        for prompt, prefix in (("m365", "01-M365"), ("github", "02-GitHub")):
            files[f"{prefix}.{lang}.txt"] = (kit[lang][prompt] + "\n").encode("utf-8")
    files["03-before.sql"] = (kit["wrong"] + "\n").encode("utf-8")
    files["04-expected.sql"] = (kit["fixed"] + "\n").encode("utf-8")
    pack(company, files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path, help="Write new ZIP files in this directory")
    package(parser.parse_args().output)
