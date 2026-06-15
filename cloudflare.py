import shutil
import re
import asyncio


class CloudflareTunnel:
    def __init__(self, local_port: int):
        self.local_port = local_port
        self.process = None
        self.url = None

    def is_available(self) -> bool:
        return shutil.which("cloudflared") is not None

    async def start(self):
        if not self.is_available():
            raise RuntimeError("cloudflared not found in PATH")
        # cloudflared free tunnel 不支持 ws:// origin，但支持 http:// origin 上的 WebSocket upgrade
        cmd = ["cloudflared", "tunnel", "--url", f"http://127.0.0.1:{self.local_port}"]
        self.process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        while True:
            line = await self.process.stderr.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="ignore")
            m = re.search(r"https://[a-z0-9\-]+\.trycloudflare\.com", text)
            if m:
                self.url = m.group(0).replace("https://", "wss://")
                return self.url
        raise RuntimeError("failed to parse tunnel URL from cloudflared output")

    async def stop(self):
        if self.process is None:
            return
        try:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except asyncio.TimeoutError:
                try:
                    self.process.kill()
                    await self.process.wait()
                except ProcessLookupError:
                    pass
        except ProcessLookupError:
            pass
        finally:
            self.process = None
            self.url = None
