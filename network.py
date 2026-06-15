import asyncio
import websockets
from protocol import encode, decode, move_message, sync_message


class GameServer:
    def __init__(self, game, host="0.0.0.0", port=8765):
        self.game = game
        self.host = host
        self.port = port
        self.client = None
        self.server = None
        self.on_disconnect = None

    async def handler(self, websocket):
        if self.client is not None:
            await websocket.send(encode({"type": "error", "message": "room full"}))
            return
        self.client = websocket
        await websocket.send(encode(sync_message(self.game.to_fen())))
        try:
            async for message in websocket:
                await self._handle_message(message)
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.client = None
            if self.on_disconnect:
                self.on_disconnect()

    async def _handle_message(self, raw):
        try:
            msg = decode(raw)
        except Exception:
            return
        if msg.get("type") == "move":
            src = tuple(msg["from"])
            dst = tuple(msg["to"])
            await self.make_move(src, dst)

    async def make_move(self, src, dst):
        if self.game.make_move(*src, *dst):
            await self.broadcast(sync_message(self.game.to_fen()))
            return True
        return False

    async def broadcast(self, msg):
        if self.client:
            try:
                await self.client.send(encode(msg))
            except websockets.exceptions.ConnectionClosed:
                self.client = None

    async def start(self):
        self.server = await websockets.serve(self.handler, self.host, self.port)

    async def stop(self):
        if self.client:
            await self.client.close()
            self.client = None
        if self.server:
            self.server.close()
            await self.server.wait_closed()


class GameClient:
    def __init__(self, url, on_sync=None, on_disconnect=None):
        self.url = url
        self.on_sync = on_sync
        self.on_disconnect = on_disconnect
        self.websocket = None
        self.connected = False

    async def connect(self):
        self.websocket = await websockets.connect(self.url)
        self.connected = True
        try:
            async for message in self.websocket:
                await self._handle_message(message)
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.connected = False
            if self.on_disconnect:
                self.on_disconnect()

    async def _handle_message(self, raw):
        try:
            msg = decode(raw)
        except Exception:
            return
        if msg.get("type") == "sync" and self.on_sync:
            self.on_sync(msg["board"])
        elif msg.get("type") == "error":
            if self.on_sync:
                self.on_sync(None, error=msg.get("message"))

    async def send_move(self, src, dst):
        if self.websocket:
            await self.websocket.send(encode(move_message(list(src), list(dst))))

    async def close(self):
        if self.websocket:
            await self.websocket.close()
            self.websocket = None
        self.connected = False
