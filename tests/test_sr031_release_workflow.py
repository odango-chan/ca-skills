"""Structural guards for the guarded SR-031 release workflow.

These tests protect two properties that are easy to break silently:

1. **The release gate is reachable.** ``verify_sr031_source_bundle.py --release``
   refuses with ``BUNDLE_ARTIFACT_NOT_PROVIDED`` unless a built bundle is passed
   in. If the workflow's release-gate step never supplies one, the guarded
   pipeline can never publish even after owner sign-off, the private source
   token and ``SR031_RELEASE_APPROVED`` are all present.
2. **The publication step uploads files only.** ``gh release create`` takes
   release assets; a bare ``dist/*`` glob also matches the built bundle
   directory.

They assert workflow *shape*, not a release: nothing here authorizes or
performs a publication, and no test relaxes a gate.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RELEASE_WORKFLOW = ROOT / ".github/workflows/sr-031-source-bundle-release.yml"
PUBLISHER_WORKFLOW = ROOT / ".github/workflows/sr-031-source-bundle.yml"
RELEASE_BUNDLE_DIR = "dist/ca-openapi-3gpp-sr031"


def load_workflow(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise AssertionError(f"workflow is not a mapping: {path}")
    return data


def job_steps(workflow: dict, job: str = "bundle") -> list[dict]:
    jobs = workflow.get("jobs") or {}
    if job not in jobs:
        raise AssertionError(f"workflow has no {job!r} job")
    return list(jobs[job].get("steps") or [])


def step_named(steps: list[dict], name: str) -> dict:
    for step in steps:
        if step.get("name") == name:
            return step
    raise AssertionError(f"step not found: {name!r}")


def triggers(workflow: dict) -> dict:
    # PyYAML resolves the YAML 1.1 ``on`` key to the boolean True.
    for key in (True, "on"):
        if key in workflow:
            return workflow[key] or {}
    raise AssertionError("workflow has no 'on' trigger block")


class ReleaseGateReachabilityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.workflow = load_workflow(RELEASE_WORKFLOW)
        self.steps = job_steps(self.workflow)

    def test_release_gate_supplies_the_built_bundle(self) -> None:
        step = step_named(self.steps, "Release gate (must pass before any publication)")
        run = step.get("run") or ""
        self.assertIn("--release", run)
        self.assertIn(
            f"--verify-bundle {RELEASE_BUNDLE_DIR}",
            run,
            "the release gate step must pass the audited bundle; without it "
            "--release is permanently blocked by BUNDLE_ARTIFACT_NOT_PROVIDED",
        )
        self.assertIn("--source-root", run, "the bundle must be re-compared against the pinned source")
        self.assertIn("SOURCE_AVAILABLE", run, "the bundle may only be supplied when the audited source was fetched")

    def test_release_gate_keeps_the_bundle_out_of_the_gate_when_source_is_missing(self) -> None:
        step = step_named(self.steps, "Release gate (must pass before any publication)")
        run = step.get("run") or ""
        # The audited bundle only exists when the source step reported availability.
        self.assertIn('SOURCE_AVAILABLE:-false', run)
        self.assertIn('"${SOURCE_AVAILABLE:-false}" == "true"', run)

    def test_release_gate_output_still_fails_closed(self) -> None:
        step = step_named(self.steps, "Release gate (must pass before any publication)")
        run = step.get("run") or ""
        self.assertIn('echo "release_ready=false"', run)
        self.assertIn("RELEASE_GATE_BLOCKED", run)

    def test_publication_requires_every_external_gate(self) -> None:
        step = step_named(self.steps, "Refuse publication unless every gate is satisfied")
        run = step.get("run") or ""
        for guard in ("SOURCE_AVAILABLE", "RELEASE_READY", "APPROVED"):
            self.assertIn(guard, run, f"publication guard {guard} must stay enforced")
        self.assertIn("exit 1", run)

    def test_publication_uploads_files_only(self) -> None:
        step = step_named(self.steps, "Publish the GitHub Release")
        run = step.get("run") or ""
        self.assertNotIn(
            "dist/* ",
            run,
            "a bare dist/* also matches the built bundle directory, which gh release create cannot upload",
        )
        self.assertIn("dist/*.zip", run)
        self.assertIn("dist/SHA256SUMS", run)
        self.assertIn("--verify-tag", run)

    def test_publication_checks_tag_identity_before_external_gates(self) -> None:
        identity = step_named(self.steps, "Verify the release tag identity")
        publish = step_named(self.steps, "Publish the GitHub Release")
        self.assertEqual(identity["if"], publish["if"])
        self.assertLess(self.steps.index(identity), self.steps.index(publish))
        bash = "bash"
        if os.name == "nt":
            bash = str(Path(shutil.which("git")).resolve().parents[1] / "bin" / "bash.exe")
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args: str) -> str:
                return subprocess.check_output(
                    ["git", "-C", tmp, *args], text=True, stderr=subprocess.STDOUT
                ).strip()

            git("init", "-q")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "First")
            git("update-ref", "refs/tags/sr-031-stale", "HEAD")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "Second")
            git("update-ref", "refs/tags/sr-031-fixture", "HEAD")
            git("update-ref", "refs/tags/sr-031-dry-run", "HEAD")

            for ref, tag, expected in (
                ("refs/heads/main", "sr-031-dry-run", "formal SR-031 tag ref"),
                ("refs/tags/sr-031-dry-run", "sr-031-dry-run", "formal SR-031 tag ref"),
                ("refs/tags/sr-031-missing", "sr-031-missing", "point to the checkout commit"),
                ("refs/tags/sr-031-stale", "sr-031-stale", "point to the checkout commit"),
                ("refs/tags/sr-031-fixture", "sr-031-other", "does not match"),
                ("refs/tags/sr-031-fixture", "sr-031-fixture", None),
            ):
                with self.subTest(ref=ref, tag=tag):
                    result = subprocess.run(
                        [bash, "-c", identity["run"]],
                        cwd=tmp,
                        env={**os.environ, "GITHUB_REF": ref, "TAG": tag,
                             "SOURCE_AVAILABLE": "true", "RELEASE_READY": "true", "APPROVED": "true"},
                        text=True,
                        capture_output=True,
                    )
                    self.assertEqual(result.returncode, 1 if expected else 0, result.stderr)
                    if expected:
                        self.assertIn(expected, result.stdout)

    def test_workflow_never_creates_a_tag(self) -> None:
        text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("git tag", text, "the guarded workflow must not create the release tag itself")
        self.assertNotIn("/git/refs", text, "the guarded workflow must not create tag refs through the API")

    def test_published_assets_are_verified_after_publication(self) -> None:
        step = step_named(self.steps, "Verify the published release assets")
        run = step.get("run") or ""
        self.assertIn("gh release download", run)
        self.assertIn("sha256sum -c SHA256SUMS", run)
        self.assertIn("cmp", run, "the published archive must be byte-identical to the audited build")
        self.assertIn("asset_count", run, "the release must carry exactly the archive and its checksum")
        condition = step.get("if") or ""
        self.assertIn("confirm_release == true", condition)
        self.assertIn("github.event_name == 'push'", condition)


class PublisherWorkflowTriggerTest(unittest.TestCase):
    def test_release_docs_are_gated_on_main_push(self) -> None:
        workflow = load_workflow(PUBLISHER_WORKFLOW)
        push = triggers(workflow).get("push") or {}
        paths = push.get("paths") or []
        self.assertIn(
            "docs/releases/sr-031-*.md",
            paths,
            "a docs-only push to main must still run the SR-031 bundle gate",
        )


if __name__ == "__main__":
    unittest.main()
