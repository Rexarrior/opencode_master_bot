"""OpenCode server and runner — two-process model."""

import asyncio
import json
import os
import re
import shutil
import sys
from typing import Callable, Awaitable

import structlog

from src.bot.config import BotConfig

logger = structlog.get_logger()

_ANSI_RE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')
_PORT_RE = re.compile(r'localhost[:/](\d+)')


def _resolve_opencode(path: str) -> list[str]:
    """Resolve opencode binary path for cross-platform compatibility.
    
    On Windows, npm installs .ps1/.cmd wrappers that can't be launched
    directly via create_subprocess_exec. We detect this and wrap the
    command appropriately.
    """
    # If absolute path exists, use it directly
    if os.path.isabs(path) and os.path.isfile(path):
        return [path]
    
    # Try to find in PATH
    resolved = shutil.which(path)
    if resolved is None:
        # Not found — return as-is and let the OS fail with clear error
        return [path]
    
    # On Windows, check if it's a .ps1 or .cmd wrapper
    if sys.platform == "win32":
        ext = os.path.splitext(resolved)[1].lower()
        if ext == ".ps1":
            # PowerShell script — run via powershell
            return ["powershell", "-ExecutionPolicy", "Bypass", "-File", resolved]
        elif ext == ".cmd" or ext == ".bat":
            # Batch file — run via cmd
            return ["cmd", "/c", resolved]
        # If it's a .exe or no extension, use directly
        return [resolved]
    
    return [resolved]


def _resolve_opencode(path: str) -> list[str]:
    """Resolve opencode binary path for cross-platform compatibility.
    
    On Windows, npm installs .ps1/.cmd wrappers that can't be launched
    directly via create_subprocess_exec. We detect this and wrap the
    command appropriately.
    """
    # If absolute path exists, use it directly
    if os.path.isabs(path) and os.path.isfile(path):
        return [path]
    
    # Try to find in PATH
    resolved = shutil.which(path)
    if resolved is None:
        # Not found — return as-is and let the OS fail with clear error
        return [path]
    
    # On Windows, check if it's a .ps1 or .cmd wrapper
    if sys.platform == "win32":
        ext = os.path.splitext(resolved)[1].lower()
        if ext == ".ps1":
            # PowerShell script — run via powershell
            return ["powershell", "-ExecutionPolicy", "Bypass", "-File", resolved]
        elif ext == ".cmd" or ext == ".bat":
            # Batch file — run via cmd
            return ["cmd", "/c", resolved]
        # If it's a .exe or no extension, use directly
        return [resolved]
    
    return [resolved]


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from text."""
    return _ANSI_RE.sub('', text)


class OpenCodeError(Exception):
    """Raised when OpenCode exits with non-zero code."""
    pass


class OpenCodeServer:
    """Manages the opencode serve background process."""

    def __init__(self, config: BotConfig) -> None:
        self.config = config
        self._process: asyncio.subprocess.Process | None = None
        self._port: int | None = None
        self._base_url: str | None = None
        self._drain_task: asyncio.Task | None = None

    async def start(self) -> str:
        """Start opencode serve, return base URL."""
        cmd = _resolve_opencode(self.config.opencode_path)
        args = cmd + ["serve", "--port", "0", "--hostname", "127.0.0.1"]
        logger.info("starting_opencode_server", cmd=args)
        self._process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            stdin=asyncio.subprocess.DEVNULL,
            cwd=self.config.project_path or None,
        )
        self._port = await self._read_port_from_stderr(timeout=30.0)
        self._base_url = f"http://127.0.0.1:{self._port}"
        self._drain_task = asyncio.create_task(self._drain_stderr())
        logger.info("opencode_server_started", port=self._port, url=self._base_url)
        return self._base_url

    async def _read_port_from_stderr(self, timeout: float) -> int:
        """Read port from stderr output."""
        try:
            assert self._process is not None
            assert self._process.stderr is not None
            line = await asyncio.wait_for(
                self._process.stderr.readline(), timeout=timeout
            )
            text = line.decode("utf-8", errors="replace")
            match = _PORT_RE.search(text)
            if match:
                return int(match.group(1))
            # Try reading more lines
            for _ in range(50):
                line = await asyncio.wait_for(
                    self._process.stderr.readline(), timeout=timeout
                )
                text = line.decode("utf-8", errors="replace")
                match = _PORT_RE.search(text)
                if match:
                    return int(match.group(1))
        except asyncio.TimeoutError:
            pass
        raise RuntimeError("Could not detect OpenCode server port")

    async def _drain_stderr(self) -> None:
        """Background task to drain stderr pipe and prevent buffer fill."""
        try:
            assert self._process is not None
            assert self._process.stderr is not None
            while True:
                line = await self._process.stderr.readline()
                if not line:
                    break
        except Exception:
            pass

    async def stop(self) -> None:
        """Kill the server process."""
        if self._process:
            try:
                self._process.kill()
                await self._process.wait()
            except ProcessLookupError:
                pass
        if self._drain_task and not self._drain_task.done():
            self._drain_task.cancel()
            try:
                await self._drain_task
            except asyncio.CancelledError:
                pass
        logger.info("opencode_server_stopped")

    @property
    def base_url(self) -> str:
        if not self._base_url:
            raise RuntimeError("Server not started")
        return self._base_url


class OpenCodeRunner:
    """Manages OpenCode client execution with streaming."""

    def __init__(self, server: OpenCodeServer, config: BotConfig) -> None:
        self.server = server
        self.config = config
        self._process: asyncio.subprocess.Process | None = None
        self._running = False

    async def run(
        self,
        prompt: str,
        on_chunk: Callable[[str], Awaitable[None]],
        continue_session: bool = False,
        timeout: float = 600.0,
    ) -> str:
        """Run OpenCode with prompt via attach. Streams output via on_chunk."""
        cmd = _resolve_opencode(self.config.opencode_path)
        args = cmd + ["run", "--attach", self.server.base_url]
        if continue_session:
            args.append("--continue")
        args.extend(["--format", "json", "--", prompt])

        self._process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            stdin=asyncio.subprocess.DEVNULL,
            cwd=self.config.project_path or None,
        )
        self._running = True

        full_text: list[str] = []
        loop = asyncio.get_running_loop()
        start_time = loop.time()
        try:
            assert self._process.stdout is not None
            async for line in self._process.stdout:
                elapsed = loop.time() - start_time
                remaining = timeout - elapsed
                if remaining <= 0:
                    await self.kill()
                    raise asyncio.TimeoutError("OpenCode run exceeded timeout")
                raw = line.decode("utf-8", errors="replace").strip()
                if not raw:
                    continue
                for event_text in raw.split("\n"):
                    event_text = strip_ansi(event_text).strip()
                    if not event_text:
                        continue
                    try:
                        event = json.loads(event_text)
                        if event.get("type") == "text":
                            text = event["part"]["text"]
                            full_text.append(text)
                            await on_chunk(text)
                    except json.JSONDecodeError:
                        pass  # Non-JSON line (model name, etc.)

            await self._process.wait()
        except asyncio.TimeoutError:
            await self.kill()
            raise
        finally:
            self._running = False

        if self._process.returncode != 0:
            raise OpenCodeError(
                f"OpenCode exited with code {self._process.returncode}"
            )

        return "".join(full_text)

    async def kill(self) -> None:
        """Kill the running client process."""
        if self._process and self._running:
            try:
                self._process.kill()
                await self._process.wait()
            except ProcessLookupError:
                pass
        self._running = False
