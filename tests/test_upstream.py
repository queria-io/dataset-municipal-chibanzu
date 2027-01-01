"""Check version selection without accessing a network or running the publisher."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


class TestUpstream(unittest.TestCase):
    def test_catalog_and_message_agree(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "scripts").mkdir()
        shutil.copyfile(Path(__file__).resolve().parents[1] / "scripts/build.sh", root / "scripts/build.sh")
        build = root / "shared/scripts/build-fdl.sh"
        build.parent.mkdir(parents=True)
        build.write_text('#!/bin/bash\necho "$UPSTREAM_GEOSPATIAL"\necho "$FDL_MESSAGE"\n')
        build.chmod(0o755)
        curl = root / "curl"
        curl.write_text('#!/bin/bash\necho "$VERSION"\n')
        curl.chmod(0o755)

        def run(version):
            env = dict(PATH=str(root) + os.pathsep + os.environ["PATH"], VERSION=version, FDL_MESSAGE="update")
            return subprocess.run(["bash", "scripts/build.sh"], cwd=root, env=env, capture_output=True, text=True)

        version = "01912345-6789-7890-aaaa-0123456789ab"
        result = run(version)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            f"versions/{version}/", "update", "",
            f"Upstream-geospatial: https://data.queria.io/datasets/queria/geospatial/versions/{version}/metadata.db",
        ])
        self.assertNotEqual(run("invalid").returncode, 0)
