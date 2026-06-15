import asyncio
import curses
import threading
import socket
import logging

from game import Game
from network import GameServer, GameClient
from cloudflare import CloudflareTunnel
from ui import UI

# 抑制 websockets/cloudflared 的内部异常刷屏
logging.getLogger("websockets").setLevel(logging.CRITICAL)
logging.getLogger("asyncio").setLevel(logging.CRITICAL)


PORT = 8765


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


async def host_game(ui):
    game = Game()
    server = GameServer(game, port=PORT)
    await server.start()
    ui.log("INFO local websocket server started")

    # 自检：确认本地 Server 真的在监听
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.settimeout(2)
        s.connect(("127.0.0.1", PORT))
        s.close()
        ui.log(f"INFO local port {PORT} is listening")
    except Exception as e:
        s.close()
        ui.log(f"WARN local port {PORT} not reachable: {e}")

    tunnel = CloudflareTunnel(PORT)
    public_url = None
    try:
        public_url = await tunnel.start()
        ui.log(f"INFO tunnel url={public_url}")
    except RuntimeError as e:
        ui.log(f"WARN {e}")

    local_url = f"ws://{get_local_ip()}:{PORT}"
    ui.log(f"INFO local url={local_url}")

    state = {
        "running": True,
        "disconnected": False,
        "opponent_connected": False,
        "local_ready": False,
        "opponent_ready": False,
        "started": False,
    }

    def on_server_connect(side):
        if side == "b":
            state["opponent_connected"] = True
            ui.log("INFO opponent joined, press R when ready")

    def on_server_disconnect(side):
        state["disconnected"] = True
        if side == "b":
            state["opponent_connected"] = False
            state["opponent_ready"] = False
            state["started"] = False

    server.on_connect = on_server_connect
    server.on_disconnect = on_server_disconnect

    client = GameClient(f"ws://127.0.0.1:{PORT}", side="r")
    received_sync = False

    def on_sync(fen, turn, status, undo_counts):
        nonlocal received_sync
        if fen:
            received_sync = True
            game.sync_from_fen(fen, undo_counts)

    def on_start():
        state["started"] = True
        ui.log("INFO both ready, game started")

    def on_disconnect():
        state["disconnected"] = True

    def on_chat(text, from_side):
        label = "红方" if from_side == "r" else "黑方"
        ui.log(f"CHAT [{label}] {text}")

    def on_error(message):
        ui.log(f"WARN {message}")

    client.on_sync = on_sync
    client.on_start = on_start
    client.on_disconnect = on_disconnect
    client.on_chat = on_chat
    client.on_error = on_error

    async def client_task():
        try:
            await client.connect()
        except Exception as e:
            ui.log(f"WARN host client connection failed: {e}")

    task = asyncio.create_task(client_task())

    # 等待本地 client 连上并收到第一次 sync
    connected_and_synced = False
    for _ in range(200):
        await asyncio.sleep(0.05)
        if client.connected and received_sync:
            connected_and_synced = True
            break
    if not connected_and_synced:
        ui.log("WARN host client did not connect to local server")
        ui.log("INFO press any key to exit")
        await asyncio.sleep(0.5)
        ui.stdscr.getch()
        state["running"] = False
        await client.close()
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        await server.stop()
        await tunnel.stop()
        return

    ui.log("INFO host ready, waiting for opponent...")

    async def send_move(src, dst):
        await client.send_move(src, dst)

    async def send_chat(text):
        await client.send_chat(text)

    async def send_undo():
        await client.send_undo()

    async def send_ready():
        await client.send_ready()

    await run_ui_loop(
        ui, game, side="r",
        send_move_callback=send_move,
        send_chat_callback=send_chat,
        send_undo_callback=send_undo,
        send_ready_callback=send_ready,
        state=state,
    )
    state["running"] = False
    await client.close()
    if not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    await server.stop()
    await tunnel.stop()


async def join_game(ui, url):
    game = Game()

    state = {
        "running": True,
        "disconnected": False,
        "opponent_connected": False,
        "local_ready": False,
        "opponent_ready": False,
        "started": False,
    }

    client = GameClient(url, side="b")
    received_sync = False

    def on_sync(fen, turn, status, undo_counts):
        nonlocal received_sync
        if fen:
            received_sync = True
            game.sync_from_fen(fen, undo_counts)
            if not state["opponent_connected"]:
                state["opponent_connected"] = True
                ui.log("INFO connected, press R when ready")

    def on_start():
        state["started"] = True
        ui.log("INFO both ready, game started")

    def on_disconnect():
        state["disconnected"] = True

    def on_chat(text, from_side):
        label = "红方" if from_side == "r" else "黑方"
        ui.log(f"CHAT [{label}] {text}")

    def on_error(message):
        ui.log(f"WARN {message}")

    client.on_sync = on_sync
    client.on_start = on_start
    client.on_disconnect = on_disconnect
    client.on_chat = on_chat
    client.on_error = on_error

    async def connect_task():
        try:
            await client.connect()
        except Exception as e:
            ui.log(f"WARN connection failed: {e}")

    task = asyncio.create_task(connect_task())
    ui.log(f"INFO connecting to {url}")

    # 等待第一次 sync
    connected_and_synced = False
    for _ in range(200):
        await asyncio.sleep(0.05)
        if client.connected and received_sync:
            connected_and_synced = True
            break
    if not connected_and_synced:
        ui.log("WARN failed to join game, check URL and try again")
        ui.log("INFO press any key to exit")
        # 给 on_error 回调一点时间把具体原因打印出来
        await asyncio.sleep(0.5)
        ui.stdscr.getch()
        state["running"] = False
        await client.close()
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        return

    async def send_move(src, dst):
        await client.send_move(src, dst)

    async def send_chat(text):
        await client.send_chat(text)

    async def send_undo():
        await client.send_undo()

    async def send_ready():
        await client.send_ready()

    await run_ui_loop(
        ui, game, side="b",
        send_move_callback=send_move,
        send_chat_callback=send_chat,
        send_undo_callback=send_undo,
        send_ready_callback=send_ready,
        state=state,
    )
    state["running"] = False
    await client.close()
    if not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


async def run_ui_loop(ui, game, side, send_move_callback, send_chat_callback,
                      send_undo_callback, send_ready_callback, state):
    loop = asyncio.get_running_loop()
    ui_input_queue = asyncio.Queue()

    # 禁用鼠标事件，避免滚轮等产生 ESC 序列干扰输入
    try:
        curses.mousemask(0)
    except curses.error:
        pass

    def input_thread():
        while state["running"]:
            try:
                key = ui.stdscr.getch()
                # 忽略鼠标滚轮/未知 ESC 序列，只传递已知按键
                if key in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_LEFT, curses.KEY_RIGHT,
                           curses.KEY_ENTER, 10, 13, 27, ord("q"), ord("c"), ord("u"), ord("r")):
                    loop.call_soon_threadsafe(ui_input_queue.put_nowait, key)
                elif 0 <= key <= 255:
                    # 普通 ASCII 字符
                    loop.call_soon_threadsafe(ui_input_queue.put_nowait, key)
                # 其他 keycode（鼠标滚轮等）直接忽略
            except Exception:
                break

    threading.Thread(target=input_thread, daemon=True).start()

    while state["running"]:
        ui.draw(game.board, game.turn, side, game.status, game.undo_counts)
        try:
            key = ui_input_queue.get_nowait()
        except asyncio.QueueEmpty:
            try:
                await asyncio.sleep(0.05)
            except asyncio.CancelledError:
                break
            if state["disconnected"]:
                ui.popup("对方已断开连接", wait_key=True)
                state["disconnected"] = False
            continue

        if key == curses.KEY_UP:
            ui.move_cursor(-1, 0, game.board)
        elif key == curses.KEY_DOWN:
            ui.move_cursor(1, 0, game.board)
        elif key == curses.KEY_LEFT:
            ui.move_cursor(0, -1, game.board)
        elif key == curses.KEY_RIGHT:
            ui.move_cursor(0, 1, game.board)
        elif key == 27 or key == ord("q"):
            break
        elif key == ord("c"):
            text = ui.prompt("chat: ")
            if text:
                ui.log(f"CHAT [我] {text}")
                await send_chat_callback(text)
        elif key == ord("u"):
            await send_undo_callback()
        elif key == ord("r"):
            if not state["local_ready"]:
                state["local_ready"] = True
                ui.log("INFO you are ready, waiting for opponent...")
                await send_ready_callback()
            else:
                ui.log("INFO already ready")
        elif key in (ord("\n"), curses.KEY_ENTER, 10, 13):
            if not state["started"]:
                if not state["opponent_connected"]:
                    ui.log("WARN waiting for opponent to join")
                elif not state["local_ready"]:
                    ui.log("WARN press R to ready")
                elif not state["started"]:
                    ui.log("WARN waiting for opponent to ready")
                continue

            cr, cc = ui.cursor
            br, bc = ui._screen_to_board(cr, cc)

            if ui.selected is None:
                piece = game.board.piece_at(br, bc)
                if piece and game.board._is_own_piece(piece) and game.turn == side:
                    ui.selected = (cr, cc)
                    # 计算合法目标并转成屏幕坐标
                    raw_targets = _find_targets(game.board, br, bc)
                    screen_targets = [ui._board_to_screen(tr, tc) for tr, tc in raw_targets]
                    ui.set_valid_targets(screen_targets)
            else:
                if (cr, cc) in ui.valid_targets:
                    src = ui._screen_to_board(*ui.selected)
                    dst = ui._screen_to_board(cr, cc)
                    await send_move_callback(src, dst)
                ui.clear_selection()


def _find_targets(board, sr, sc):
    targets = []
    for dr in range(board.ROWS):
        for dc in range(board.COLS):
            if board.is_legal_move(sr, sc, dr, dc):
                targets.append((dr, dc))
    return targets


def menu(stdscr):
    curses.curs_set(1)
    stdscr.clear()
    stdscr.addstr(2, 2, "终端象棋 (上班摸鱼版)")
    stdscr.addstr(4, 2, "[1] 创建对局（红方）")
    stdscr.addstr(5, 2, "[2] 加入对局（黑方）")
    stdscr.addstr(6, 2, "[q] 退出")
    stdscr.addstr(8, 2, "选择: ")
    stdscr.refresh()
    while True:
        ch = stdscr.getch()
        if ch == ord("1"):
            return "host"
        elif ch == ord("2"):
            return "join"
        elif ch == ord("q"):
            return None


def ask_url(stdscr):
    curses.echo()
    stdscr.clear()
    stdscr.addstr(2, 2, "输入对方 URL (wss://... 或 ws://...): ")
    stdscr.refresh()
    url = stdscr.getstr(3, 2, 120).decode("utf-8")
    curses.noecho()
    url = url.strip()
    if url.startswith("http://"):
        url = "ws://" + url[7:]
    elif url.startswith("https://"):
        url = "wss://" + url[8:]
    return url


def main_curses(stdscr):
    mode = menu(stdscr)
    if mode is None:
        return

    url = None
    if mode == "join":
        url = ask_url(stdscr)
        if not url.strip():
            return

    ui = UI(stdscr)
    try:
        if mode == "host":
            asyncio.run(host_game(ui))
        else:
            asyncio.run(join_game(ui, url))
    except KeyboardInterrupt:
        pass


def main():
    curses.wrapper(main_curses)


if __name__ == "__main__":
    main()
