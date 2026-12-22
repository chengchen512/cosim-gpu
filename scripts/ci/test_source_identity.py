# SPDX-License-Identifier: Apache-2.0

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.ci import runtime_artifact


class SourceIdentityTests(unittest.TestCase):
    def test_inline_backend_source_is_identified_by_its_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backend = root / "resources/simulators/fixture"
            backend.mkdir(parents=True)
            (backend / "recipe.toml").write_text("""schema=1
[source]
path="implementation"
[build]
entry="build.py"
config="default"
binary="model"
[runtime]
""")
            (backend / "build.py").write_text("")
            source = root / "implementation"
            source.mkdir()
            (source / "main.py").write_text("print('model')\n")

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", str(root), *args], text=True
                ).strip()

            git("init", "--quiet")
            git("add", ".")
            git(
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "fixture",
            )
            expected = git("rev-parse", "HEAD:implementation")
            with patch.object(runtime_artifact, "ROOT", root):
                identity = runtime_artifact.source_identity("fixture")
            self.assertEqual(
                identity,
                {"project": git("rev-parse", "HEAD"), "simulator": expected},
            )

    def test_submodule_identity_reads_gitlink_without_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "parent"
            sub = Path(directory) / "sub"
            root.mkdir()
            sub.mkdir()

            def git(repo, *args):
                return subprocess.check_output(
                    ["git", "-C", str(repo), *args], text=True
                ).strip()

            git(sub, "init", "--quiet")
            (sub / "README").write_text("sub\n")
            git(sub, "add", ".")
            git(
                sub,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "sub",
            )
            sub_sha = git(sub, "rev-parse", "HEAD")

            git(root, "init", "--quiet")
            backend = root / "resources/simulators/fixture"
            backend.mkdir(parents=True)
            (backend / "recipe.toml").write_text("""schema=1
[source]
path="third_party/fixture"
[build]
entry="build.py"
config="default"
binary="model"
[runtime]
""")
            (backend / "build.py").write_text("")
            (root / ".gitmodules").write_text(
                '[submodule "fixture"]\n'
                "\tpath = third_party/fixture\n"
                "\turl = https://example.invalid/fixture.git\n"
            )
            (root / "third_party/fixture").mkdir(parents=True)
            git(root, "add", ".")
            git(
                root,
                "update-index",
                "--add",
                "--cacheinfo",
                f"160000,{sub_sha},third_party/fixture",
            )
            git(
                root,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "parent",
            )
            with patch.object(runtime_artifact, "ROOT", root):
                identity = runtime_artifact.source_identity(
                    "fixture", require_checkout=False
                )
            self.assertEqual(
                identity,
                {
                    "project": git(root, "rev-parse", "HEAD"),
                    "simulator": sub_sha,
                },
            )


if __name__ == "__main__":
    unittest.main()
