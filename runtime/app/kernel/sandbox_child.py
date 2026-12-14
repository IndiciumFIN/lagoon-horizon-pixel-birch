"""Efeito isolado. Entra já em namespaces; tranca capacidades, chroot e seccomp."""
import ctypes
import json
import os
import resource
import socket
import sys

# x86_64. Denylist, não allowlist: o interpretador ainda precisa do restante.
BLOCKED = (
    41, 42, 43, 44, 45, 46, 49, 50, 288,
    101, 103, 135, 155, 163, 164, 165, 166, 167, 168, 169, 175, 176,
    212, 246, 272, 298, 308, 310, 311, 312, 313, 319, 321, 323, 425,
)
ARCH = 0xC000003E
SECCOMP_RET_KILL = 0x80000000
SECCOMP_RET_ERRNO = 0x00050000
SECCOMP_RET_ALLOW = 0x7FFF0000


class _Filter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_uint16), ("jt", ctypes.c_uint8), ("jf", ctypes.c_uint8), ("k", ctypes.c_uint32)]


class _Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_uint16), ("filter", ctypes.POINTER(_Filter))]


class _CapHeader(ctypes.Structure):
    _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]


class _CapData(ctypes.Structure):
    _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32), ("inheritable", ctypes.c_uint32)]


def _lock(jail: str) -> dict:
    libc = ctypes.CDLL(None, use_errno=True)
    report = {"pid": os.getpid(), "ppid": os.getppid()}
    report["sethost"] = int(libc.syscall(170, b"agcko-sandbox", 13))
    report["host"] = os.uname().nodename
    os.chroot(jail)
    os.chdir("/")
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_NPROC, (16, 16))
    resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
    for cap in range(41):
        libc.prctl(24, cap, 0, 0, 0)
    header = _CapHeader(0x20080522, 0)
    empty = (_CapData * 2)()
    report["capset"] = int(libc.syscall(126, ctypes.byref(header), ctypes.byref(empty)))
    got = (_CapData * 2)()
    libc.syscall(125, ctypes.byref(header), ctypes.byref(got))
    report["eff"] = int(got[0].effective)
    filters = [
        _Filter(0x20, 0, 0, 4),
        _Filter(0x15, 1, 0, ARCH),
        _Filter(0x06, 0, 0, SECCOMP_RET_KILL),
        _Filter(0x20, 0, 0, 0),
    ]
    for number in BLOCKED:
        filters.append(_Filter(0x15, 0, 1, number))
        filters.append(_Filter(0x06, 0, 0, SECCOMP_RET_ERRNO | 1))
    filters.append(_Filter(0x06, 0, 0, SECCOMP_RET_ALLOW))
    block = (_Filter * len(filters))(*filters)
    prog = _Prog(len(filters), block)
    report["nnp"] = int(libc.prctl(38, 1, 0, 0, 0))
    report["sec"] = int(libc.prctl(22, 2, ctypes.byref(prog)))
    try:
        socket.socket()
        report["socket"] = "open"
    except OSError as exc:
        report["socket"] = exc.errno
    try:
        os.open("/etc/passwd", os.O_RDONLY)
        report["escaped"] = True
    except OSError as exc:
        report["escaped"] = False
        report["escape_errno"] = exc.errno
    return report


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    title = payload.get("title")
    jail = os.environ.get("AGCKO_JAIL", "")
    if not isinstance(title, str) or not jail:
        print(json.dumps({"ok": False, "reason": "INVALID"}))
        return 2
    report = _lock(jail)
    report["title"] = title
    ok = (
        report["pid"] == 1
        and report["host"] == "agcko-sandbox"
        and report["eff"] == 0
        and report["socket"] == 1
        and report["escaped"] is False
        and report["sec"] == 0
    )
    report["ok"] = ok
    print(json.dumps(report))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
