from __future__ import annotations

import re
import shutil
import time
from dataclasses import dataclass

from .errors import DependencyMissingError, MeshCtlError


def require_meshctl() -> str:
    path = shutil.which("meshctl")
    if not path:
        raise DependencyMissingError("meshctl not found on PATH (install BlueZ tools that include meshctl)")
    return path


PROMPT_DEFAULTS = [
    r"\[meshctl\].*[#>]\s*$",
    r"meshctl.*[#>]\s*$",
    r"[#>]\s*$",
]


UNKNOWN_CMD_RE = re.compile(r"\b(unknown command|not found|invalid command)\b", re.IGNORECASE)


@dataclass
class MeshCtlResult:
    cmd: str
    output: str

    @property
    def unknown_command(self) -> bool:
        return bool(UNKNOWN_CMD_RE.search(self.output))


class MeshCtlSession:
    def __init__(self, *, identity: str, verbose: bool = False, prompt_regex: str | None = None):
        try:
            import pexpect  # type: ignore
        except Exception as e:  # noqa: BLE001
            raise DependencyMissingError("python dependency missing: pexpect") from e

        self._pexpect = pexpect
        self.verbose = verbose
        self.identity = identity
        self.prompt_regexes = [prompt_regex] if prompt_regex else PROMPT_DEFAULTS
        self.child = None

    def open(self) -> None:
        meshctl = require_meshctl()
        args = [meshctl, "-i", self.identity]
        self.child = self._pexpect.spawn(args[0], args[1:], encoding="utf-8", timeout=10)
        if self.verbose:
            self.child.logfile = None
        self._expect_prompt()

    def close(self) -> None:
        if not self.child:
            return
        try:
            self.child.sendline("quit")
        except Exception:
            pass
        try:
            self.child.close(force=True)
        finally:
            self.child = None

    def run(self, cmd: str, *, timeout: int = 10) -> MeshCtlResult:
        if not self.child:
            raise MeshCtlError("meshctl session not open")
        self.child.timeout = timeout
        if self.verbose:
            print(f"> {cmd}")
        self.child.sendline(cmd)
        out = self._expect_prompt()
        return MeshCtlResult(cmd=cmd, output=out)

    def read_for(self, seconds: float) -> str:
        if not self.child:
            raise MeshCtlError("meshctl session not open")
        end = time.time() + seconds
        buf: list[str] = []
        while time.time() < end:
            try:
                self.child.expect([self._prompt_union()], timeout=0.25)
                # prompt seen; keep looping to collect more async lines
                continue
            except self._pexpect.TIMEOUT:
                chunk = self.child.before
                if chunk:
                    buf.append(chunk)
                continue
        # flush remainder
        if self.child.before:
            buf.append(self.child.before)
        return "".join(buf)

    def run_first_ok(self, cmds: list[str], *, timeout: int = 10) -> MeshCtlResult:
        last: MeshCtlResult | None = None
        for cmd in cmds:
            res = self.run(cmd, timeout=timeout)
            last = res
            if not res.unknown_command:
                return res
        if last:
            return last
        raise MeshCtlError("no commands provided")

    def _prompt_union(self) -> str:
        if len(self.prompt_regexes) == 1:
            return self.prompt_regexes[0]
        return "(" + ")|(".join(self.prompt_regexes) + ")"

    def _expect_prompt(self) -> str:
        if not self.child:
            raise MeshCtlError("meshctl session not open")
        patterns = self.prompt_regexes
        try:
            self.child.expect(patterns)
        except Exception as e:  # noqa: BLE001
            raise MeshCtlError(f"failed waiting for meshctl prompt: {e}") from e
        out = self.child.before or ""
        return out


def scan_unprovisioned(session: MeshCtlSession, *, seconds: int) -> str:
    session.run_first_ok(["discover-unprovisioned on", "discover unprovisioned on", "discover-unprovisioned 1"])
    out = session.read_for(seconds)
    session.run_first_ok(["discover-unprovisioned off", "discover unprovisioned off", "discover-unprovisioned 0"])
    return out

