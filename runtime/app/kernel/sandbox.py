"""Sobe a leitura em namespaces, sem rede e sem capacidades."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CHILD = Path(__file__).with_name("sandbox_child.py")
UNSHARE = [
    "unshare",
    "--user",
    "--map-root-user",
    "--net",
    "--pid",
    "--fork",
    "--mount-proc",
    "--ipc",
    "--uts",
    "--mount",
]


class SandboxDenied(RuntimeError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def run_isolated(title: str, timeout: float = 3.0) -> dict:
    jail = tempfile.mkdtemp(prefix="agcko-jail-")
    os.chmod(jail, 0o555)
    try:
        try:
            proc = subprocess.run(
                [*UNSHARE, sys.executable, str(CHILD)],
                input=json.dumps({"title": title}).encode(),
                capture_output=True,
                timeout=timeout,
                env={"AGCKO_JAIL": jail, "PATH": "/usr/bin"},
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise SandboxDenied("TIMEOUT") from exc
    finally:
        os.chmod(jail, 0o755)
        shutil.rmtree(jail, ignore_errors=True)
    if proc.returncode != 0:
        raise SandboxDenied("SANDBOX_DENY")
    try:
        body = json.loads(proc.stdout.decode())
    except json.JSONDecodeError as exc:
        raise SandboxDenied("SANDBOX_DENY") from exc
    if not body.get("ok") or body.get("title") != title or body.get("escaped") or body.get("socket") != 1:
        raise SandboxDenied("SANDBOX_DENY")
    return body


def isolated_read(title: str, timeout: float = 3.0) -> dict:
    run_isolated(title, timeout=timeout)
    return {
        "status": "READ",
        "title": title,
        "external": False,
        "sandbox": "user+pid+net+chroot+seccomp",
    }
