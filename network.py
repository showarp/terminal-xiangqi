import asyncio
import websockets
from protocol import (
    encode,
    decode,
    join_message,
    ready_message,
    start_message,
    move_message,
    sync_message,
    chat_message,
    error_message,
    undo_message,
)


class GameServer:
    def __init__(self, game, host="0.0.0.0", port=8765):
        self.game = game
        self.host = host
        self.port = port
        self.clients = {}  # side -> websocket
        self.server = None
        self.ready = set()
        self.on_disconnect = None
        self.on_connect = None

    async def handler(self, websocket):
        # 第一个消息必须是 join，用于分配 side
        try:
            raw = await asyncio.wait_for(websocket.recv(), timeout=10)
            msg = decode(raw)
        except Exception:
            await websocket.send(encode(error_message("expected join message")))
            return

        if msg.get("type") != "join":
            await websocket.send(encode(error_message("expected join message")))
            return

        side = msg.get("side")
        if side not in ("r", "b"):
            await websocket.send(encode(error_message("invalid side")))
            return

        if side in self.clients:
            await websocket.send(encode(error_message("side occupied")))
            return

        self.clients[side] = websocket
        if self.on_connect:
            self.on_connect(side)

        # 发送当前完整状态
        await self._send_sync(websocket)

        try:
            async for message in websocket:
                await self._handle_message(side, message)
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.pop(side, None)
            self.ready.discard(side)
            if self.on_disconnect:
                self.on_disconnect(side)

    async def _handle_message(self, sender_side, raw):
        try:
            msg = decode(raw)
        except Exception:
            return
        msg_type = msg.get("type")

        if msg_type == "ready":
            self.ready.add(sender_side)
            await self.broadcast(sync_message(
                self.game.to_fen(), self.game.turn, self.game.status, self.game.undo_counts
            ))
            if len(self.ready) == 2:
                await self.broadcast(start_message())

        elif msg_type == "move":
            src = tuple(msg["from"])
            dst = tuple(msg["to"])
            ok = await self.make_move(src, dst)
            if not ok:
                await self._send_error(sender_side, "invalid move")

        elif msg_type == "undo":
            ok = await self.undo()
            if not ok:
                await self._send_error(sender_side, "cannot undo")

        elif msg_type == "chat":
            text = msg.get("text", "")
            await self.broadcast(chat_message(text, sender_side), exclude=sender_side)

    async def make_move(self, src, dst):
        if self.game.make_move(*src, *dst):
            await self.broadcast(sync_message(
                self.game.to_fen(), self.game.turn, self.game.status, self.game.undo_counts
            ))
            return True
        return False

    async def undo(self):
        if not self.game.history:
            return False
        # 撤销的是上一步，应由走那步的一方消耗悔棋次数
        side_to_charge = "b" if self.game.turn == "r" else "r"
        if self.game.undo_counts.get(side_to_charge, 0) <= 0:
            return False
        if self.game.undo():
            self.game.undo_counts[side_to_charge] -= 1
            await self.broadcast(sync_message(
                self.game.to_fen(), self.game.turn, self.game.status, self.game.undo_counts
            ))
            return True
        return False

    async def _send_sync(self, websocket):
        try:
            await websocket.send(encode(sync_message(
                self.game.to_fen(), self.game.turn, self.game.status, self.game.undo_counts
            )))
        except websockets.exceptions.ConnectionClosed:
            pass

    async def _send_error(self, side, message):
        ws = self.clients.get(side)
        if ws:
            try:
                await ws.send(encode(error_message(message)))
            except websockets.exceptions.ConnectionClosed:
                self.clients.pop(side, None)

    async def broadcast(self, msg, exclude=None):
        raw = encode(msg)
        dead = []
        tasks = []
        for side, ws in self.clients.items():
            if exclude and side == exclude:
                continue
            tasks.append(self._send(ws, raw, side, dead))
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        for side in dead:
            self.clients.pop(side, None)

    async def _send(self, ws, raw, side, dead):
        try:
            await ws.send(raw)
        except websockets.exceptions.ConnectionClosed:
            dead.append(side)

    async def start(self):
        self.server = await websockets.serve(self.handler, self.host, self.port)

    async def stop(self):
        for ws in list(self.clients.values()):
            await ws.close()
        self.clients.clear()
        if self.server:
            self.server.close()
            await self.server.wait_closed()


class GameClient:
    def __init__(self, url, side, on_sync=None, on_start=None, on_disconnect=None,
                 on_chat=None, on_error=None):
        self.url = url
        self.side = side
        self.on_sync = on_sync
        self.on_start = on_start
        self.on_disconnect = on_disconnect
        self.on_chat = on_chat
        self.on_error = on_error
        self.websocket = None
        self.connected = False

    async def connect(self):
        try:
            self.websocket = await websockets.connect(self.url)
        except websockets.exceptions.InvalidStatusCode as e:
            self.connected = False
            status = e.status_code
            hint = ""
            if status == 530:
                hint = " (Cloudflare origin error: Host 隧道未就绪或 URL 已过期，请 Host 重新创建对局)"
            elif status in (502, 503, 504):
                hint = " (Cloudflare gateway error: Host 端 cloudflared 未运行或端口未暴露)"
            elif status == 404:
                hint = " (tunnel not found: URL 可能已过期)"
            elif status == 429:
                hint = " (rate limited: 请稍后再试)"
            if self.on_error:
                self.on_error(f"连接被拒绝 HTTP {status}{hint}")
            return
        except Exception as e:
            self.connected = False
            if self.on_error:
                self.on_error(f"连接失败: {e}")
            return

        self.connected = True
        try:
            # 先发送 join 声明身份
            await self.websocket.send(encode(join_message(self.side)))
            async for message in self.websocket:
                await self._handle_message(message)
        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as e:
            if self.on_error:
                self.on_error(f"连接异常: {e}")
        finally:
            self.connected = False
            if self.on_disconnect:
                self.on_disconnect()

    async def _handle_message(self, raw):
        try:
            msg = decode(raw)
        except Exception:
            return
        msg_type = msg.get("type")
        if msg_type == "sync" and self.on_sync:
            self.on_sync(
                msg.get("board"),
                msg.get("turn"),
                msg.get("status"),
                msg.get("undo_counts"),
            )
        elif msg_type == "start" and self.on_start:
            self.on_start()
        elif msg_type == "error" and self.on_error:
            self.on_error(msg.get("message"))
        elif msg_type == "chat" and self.on_chat:
            self.on_chat(msg.get("text"), msg.get("from"))

    async def send_join(self):
        if self.websocket:
            await self.websocket.send(encode(join_message(self.side)))

    async def send_ready(self):
        if self.websocket:
            await self.websocket.send(encode(ready_message(self.side)))

    async def send_move(self, src, dst):
        if self.websocket:
            await self.websocket.send(encode(move_message(src, dst)))

    async def send_chat(self, text):
        if self.websocket:
            await self.websocket.send(encode(chat_message(text, self.side)))

    async def send_undo(self):
        if self.websocket:
            await self.websocket.send(encode(undo_message()))

    async def close(self):
        if self.websocket:
            await self.websocket.close()
            self.websocket = None
        self.connected = False
