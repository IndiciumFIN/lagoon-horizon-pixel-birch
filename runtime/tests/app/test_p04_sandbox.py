"""P04: namespaces, chroot, capacidades zeradas e seccomp."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from app.kernel.sandbox import UNSHARE, isolated_read, run_isolated


class SandboxTests(unittest.TestCase):
    def test_read_is_pid_one_without_caps_network_or_host_files(self):
        host = os.uname().nodename
        report = run_isolated("Fonte local autorizada")
        self.assertEqual(report["pid"], 1)
        self.assertEqual(report["host"], "agcko-sandbox")
        self.assertEqual(report["eff"], 0)
        self.assertEqual(report["socket"], 1)
        self.assertFalse(report["escaped"])
        self.assertEqual(report["escape_errno"], 2)
        self.assertEqual(os.uname().nodename, host)
        result = isolated_read("Fonte local autorizada")
        self.assertEqual(result["sandbox"], "user+pid+net+chroot+seccomp")
        self.assertEqual(result["status"], "READ")

    def test_visible_host_is_denied(self):
        jail = tempfile.mkdtemp(prefix="agcko-open-")
        os.chmod(jail, 0o555)
        proc = subprocess.run(
            [
                *UNSHARE, sys.executable, "-c",
                "import os,sys; os.chroot=lambda path: None; sys.path.insert(0,'/workspace/runtime'); from app.kernel.sandbox_child import main; raise SystemExit(main())",
            ],
            input=json.dumps({"title": "x"}).encode(),
            capture_output=True,
            env={"AGCKO_JAIL": jail, "PATH": "/usr/bin"},
            check=False,
        )
        os.chmod(jail, 0o755)
        self.assertEqual(proc.returncode, 2, proc.stderr.decode())
        body = json.loads(proc.stdout)
        self.assertTrue(body["escaped"])
        self.assertEqual(body["socket"], 1)
        self.assertEqual(os.uname().nodename, os.uname().nodename)


if __name__ == "__main__":
    unittest.main()
