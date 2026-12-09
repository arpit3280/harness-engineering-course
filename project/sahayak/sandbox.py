"""The environment: what the agent's tools can reach on disk, on the network, and as processes.

Three small fences. None of them trusts the model, the customer, or the data
inside the database to behave.
"""
from __future__ import annotations

import ipaddress
import os
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


class SandboxError(Exception):
    pass


# ---- 1. filesystem scope ------------------------------------------------------

class Workspace:
    """A directory the agent may read and write. Nothing outside it exists."""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative: str) -> Path:
        # resolve() follows symlinks and collapses "..", so the check below sees the real target
        target = (self.root / relative).resolve()
        if target != self.root and self.root not in target.parents:
            raise SandboxError(f"'{relative}' is outside the workspace")
        return target

    def read(self, relative: str, max_bytes: int = 20_000) -> str:
        return self.resolve(relative).read_bytes()[:max_bytes].decode(errors="replace")

    def write(self, relative: str, text: str, max_bytes: int = 100_000) -> Path:
        if len(text.encode()) > max_bytes:
            raise SandboxError(f"refusing to write more than {max_bytes} bytes")
        target = self.resolve(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target


# ---- 2. network policy -----------------------------------------------------------

class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SandboxError(f"redirect to {newurl} blocked")  # an allowed host must not bounce us elsewhere


def http_get(url: str, allow_hosts: set[str], timeout: float = 5, max_bytes: int = 100_000) -> bytes:
    """GET a URL, but only from a host on the allowlist, without redirects, with a size cap."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme not in ("http", "https"):
        raise SandboxError(f"scheme '{parsed.scheme}' is not allowed")
    if host not in allow_hosts:
        raise SandboxError(f"host '{host}' is not on the allowlist {sorted(allow_hosts)}")
    address = ipaddress.ip_address(socket.gethostbyname(host))
    if (address.is_private or address.is_loopback or address.is_link_local) and host not in ("localhost", "127.0.0.1"):
        raise SandboxError(f"host '{host}' resolves to an internal address")
    opener = urllib.request.build_opener(_NoRedirects)
    with opener.open(urllib.request.Request(url, headers={"User-Agent": "sahayak/1.0"}), timeout=timeout) as response:
        return response.read(max_bytes)


# ---- 3. processes ----------------------------------------------------------------

def run_sandboxed(argv: list[str], cwd: str | Path, timeout: float = 5, memory_mb: int = 512) -> subprocess.CompletedProcess:
    """Run a fixed command with a time limit, a memory limit, and none of our secrets.

    argv is a list built by our code. There is no shell, so nothing in it is
    ever parsed as shell syntax. Note what this does NOT do: it does not block
    the network or hide the rest of the disk. Those need a container.
    """
    def limits() -> None:
        import resource
        megabyte = 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb * megabyte, memory_mb * megabyte))
        resource.setrlimit(resource.RLIMIT_CPU, (int(timeout) + 1, int(timeout) + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (megabyte, megabyte))
        os.setsid()

    return subprocess.run(
        argv, cwd=str(cwd), timeout=timeout, capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},   # no API keys, no HOME
        preexec_fn=limits if sys.platform != "win32" else None)
