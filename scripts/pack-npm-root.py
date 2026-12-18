"""Pack only the initial npm entry point using the seven published native packages."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def get_platform(name, integrity, local, dist, staged):
    filename = f"{name}-0.1.0.tgz"
    if local:
        archive = (local / filename).read_bytes()
    else:
        url = f"https://registry.npmjs.org/{name}/-/{filename}"
        with urllib.request.urlopen(url, timeout=60) as response:
            archive = response.read(16 * 1024 * 1024)
    check("sha512-" + base64.b64encode(hashlib.sha512(archive).digest()).decode() == integrity,
          f"unexpected native tarball for {name}")
    path = dist / filename
    path.write_bytes(archive)
    prefix = f"THIRD_PARTY_NOTICES/{name}/"
    with tarfile.open(path) as tar:
        manifest = json.load(tar.extractfile("package/package.json"))
        check((manifest["name"], manifest["version"]) == (name, "0.1.0"), name)
        for item in tar:
            if not item.name.startswith("package/" + prefix):
                continue
            check(item.isfile() and ".." not in Path(item.name).parts, item.name)
            target = staged / item.name.removeprefix("package/")
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                shutil.copyfileobj(tar.extractfile(item), output)
    notices = json.loads((staged / prefix / "index.json").read_text())
    check(notices["files"] and notices["packages"], name)
    for entry in notices["files"]:
        file = staged / prefix / entry["path"]
        check(file.resolve().is_relative_to((staged / prefix).resolve()) and
              hashlib.sha256(file.read_bytes()).hexdigest() == entry["sha256"], str(file))
    return filename


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, help="directory with the pinned platform archives")
    args = parser.parse_args()
    pins = json.loads(Path("release/npm-platforms-0.1.0.json").read_text())
    node = Path("node")
    meta = json.loads((node / "package.json").read_text())
    check((meta["name"], meta["version"]) == ("llmserde", "0.1.0"), "unexpected release")
    check(meta["optionalDependencies"].pop("llmserde-win32-x64-msvc") == "0.1.0", "version")
    check(len(pins) == 7 and meta["optionalDependencies"] == dict.fromkeys(pins, "0.1.0"),
          "unexpected platform dependency set")
    meta["napi"]["targets"].remove("x86_64-pc-windows-msvc")
    dist = Path("dist").resolve()
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        staged = Path(work)
        for file in meta["files"]:
            src = Path(file) if file.startswith("LICENSE-") else node / file
            shutil.copyfile(src, staged / file)
        # Keep the generated loader in the source tree unchanged for local builds.
        loader = staged / "index.js"
        guard = """if (process.platform === 'win32' && process.arch === 'x64') {
  throw new Error('llmserde@0.1.0 has no Windows x64 npm binary. See https://llmserde.org/install.html for source builds.')
}
"""
        loader.write_text(guard + loader.read_text())
        index = {name: get_platform(name, digest, args.local, dist, staged)
                 for name, digest in pins.items()}
        meta["files"].append("THIRD_PARTY_NOTICES")
        (staged / "package.json").write_text(json.dumps(meta, indent=2) + "\n")
        packed, = json.loads(subprocess.check_output(
            ["npm", "pack", "--ignore-scripts", "--json", "--pack-destination", dist], cwd=work))
        check(packed["filename"] == "llmserde-0.1.0.tgz", "wrong archive")
        actual = {item["path"] for item in packed["files"]}
        expected = {p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file()}
        check(actual == expected, "packed files differ from staging")
        index["llmserde"] = packed["filename"]
        (dist / "packages.json").write_text(json.dumps(index, indent=2) + "\n")
        print(packed["filename"], packed["integrity"])


if __name__ == "__main__":
    main()
