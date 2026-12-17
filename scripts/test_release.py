import copy
import importlib.util
import json
from pathlib import Path
import unittest
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("release_check", ROOT / "scripts/verify-release.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class ReleasePlanTests(unittest.TestCase):
    def plan(self):
        plan = json.loads((ROOT / "release/manifest.json").read_text())
        for entry in plan["siblings"].values():
            entry["sha"] = "a" * 40
        return plan

    def test_npm_uses_local_archives_and_checks_all_before_listing_root_last(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "node").mkdir()
            (work / "dist").mkdir()
            data = (ROOT / "node/package.json").read_text()
            (work / "node/package.json").write_text(data)
            meta = json.loads(data)
            names = [*meta["optionalDependencies"], meta["name"]]
            index = {name: f"{name}-{meta['version']}.tgz" for name in names}
            (work / "dist/packages.json").write_text(json.dumps(index))
            for filename in index.values():
                (work / "dist" / filename).write_bytes(b"fixture")
            command = ["node", str(ROOT / "scripts/npm-archives.mjs"), "--list"]
            paths = subprocess.check_output(command, cwd=work, text=True)
            self.assertEqual(paths.splitlines(), ["./dist/" + f for f in index.values()])
            (work / "dist" / index[names[-2]]).unlink()
            failed = subprocess.run(command, cwd=work, capture_output=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(failed.stdout, b"")

    def test_manual_wheel_upload_and_both_macos_consumers(self):
        flow = (ROOT / ".github/workflows/release.yml").read_text()
        python = flow.split("  publish-python:\n", 1)[1].split("  smoke-test-node:", 1)[0]
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.publish_python", python)
        for job in ("npm-provenance", "publish-node"):
            self.assertIn("&& !inputs.publish_python", flow.split(f"  {job}:\n")[1].split("    steps:")[0])
        for file in ("release.yml", "rehearsal.yml"):
            workflow = (ROOT / ".github/workflows" / file).read_text()
            macos = workflow.split("  smoke-artifact-macos:\n")[1].split("\n\n")[0]
            self.assertIn("scripts/smoke-node.mjs", macos)
            for py in ("3.10", "3.13"):
                self.assertIn(f'python-version: "{py}"', macos)
            self.assertEqual(macos.count("acceptance-reference/smoke-python.py"), 2)

    def test_complete_tag_plan_is_accepted(self):
        plan = self.plan()
        module.validate(ROOT, plan, "refs/tags/v" + plan["version"])

    def test_generated_bindings_are_checked_after_build_before_consumption(self):
        guard = "git diff --exit-code -- index.js index.d.ts Cargo.lock package-lock.json"
        for workflow, consumer in [
            ("ci.yml", "node ../scripts/node-tools.mjs jest --runInBand"),
            ("release.yml", "name: node-${{ matrix.target }}"),
            ("rehearsal.yml", "name: node-${{ matrix.target }}"),
        ]:
            with self.subTest(workflow=workflow):
                source = (ROOT / ".github/workflows" / workflow).read_text()
                build = source.index("node ../scripts/node-tools.mjs napi build --platform --release")
                check = source.index(guard, build)
                self.assertLess(build, check)
                self.assertLess(check, source.index(consumer, build))

    def test_public_release_source(self):
        repository = "llmserde/llmserde-bindings"
        module.validate_public_source(repository, False)
        for name, private in [(repository, True), (repository, None),
                              ("other/llmserde-bindings", False), (repository + "-copy", False)]:
            with self.subTest(repository=name, private=private):
                with self.assertRaisesRegex(ValueError, "public"):
                    module.validate_public_source(name, private)

    def test_branch_dispatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "tag"):
            module.validate(ROOT, self.plan(), "refs/heads/main")

    def test_rehearsal_accepts_branch_but_still_requires_frozen_inputs(self):
        plan = self.plan()
        module.validate(ROOT, plan, "refs/heads/main", rehearsal=True)
        next(iter(plan["siblings"].values()))["sha"] = None
        with self.assertRaisesRegex(ValueError, "commit SHA"):
            module.validate(ROOT, plan, "refs/heads/main", rehearsal=True)

    def test_mutable_and_unfrozen_revisions_are_rejected(self):
        for revision in [None, "main", "v0.1.0", "abcd"]:
            plan = self.plan()
            if not plan["siblings"]:
                return
            if not plan["siblings"]:
                return
            next(iter(plan["siblings"].values()))["sha"] = revision
            with self.assertRaisesRegex(ValueError, "commit SHA"):
                module.validate(ROOT, plan, "refs/tags/v" + plan["version"])

    def test_missing_sibling_is_rejected(self):
        plan = self.plan()
        if plan["siblings"]:
            plan["siblings"].pop(next(iter(plan["siblings"])))
        else:
            plan["siblings"]["unexpected"] = {"sha": "a" * 40, "version": "0.1.0"}
        with self.assertRaisesRegex(ValueError, "every required sibling"):
            module.validate(ROOT, plan, "refs/tags/v" + plan["version"])

from test_release_guards import ReleaseGuardTests

if __name__ == "__main__":
    unittest.main()
