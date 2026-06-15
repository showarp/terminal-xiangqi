import asyncio
import curses
import threading
import socket

from game import Game
from network import GameServer, GameClient
from cloudflare import CloudflareTunnel
from ui import UI
from protocol import sync_message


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

    tunnel = CloudflareTunnel(PORT)
    public_url = None
    try:
        public_url = await tunnel.start()
        ui.log(f"INFO tunnel url={public_url}")
    except RuntimeError as e:
        ui.log(f"WARN {e}")

    local_url = f"ws://{get_local_ip()}:{PORT}"
    ui.log(f"INFO local url={local_url}")
    ui.log("INFO waiting for opponent...")

    state = {"running": True, "disconnected": False}

    def on_disconnect():
        state["disconnected"] = True

    server.on_disconnect = on_disconnect

    async def send_move(src, dst):
        await server.broadcast(sync_message(game.to_fen()))

    await run_ui_loop(ui, game, side="r", send_move_callback=send_move, state=state)
    state["running"] = False
    await server.stop()
    await tunnel.stop()


async def join_game(ui, url):
    game = Game()
    received_sync = False

    def on_sync(fen):
        nonlocal received_sync
        if fen:
            received_sync = True
            game.sync_from_fen(fen)

    client = GameClient(url, on_sync=on_sync)

    state = {"running": True, "disconnected": False}

    def on_disconnect():
        state["disconnected"] = True

    client.on_disconnect = on_disconnect

    async def connect_task():
        try:
            await client.connect()
        except Exception as e:
            ui.log(f"WARN connection failed: {e}")

    task = asyncio.create_task(connect_task())
    ui.log(f"INFO connecting to {url}")

    # 等待第一次 sync
    for _ in range(100):
        await asyncio.sleep(0.05)
        if received_sync:
            break
    if not received_sync:
        ui.log("WARN did not receive initial board sync")

    await run_ui_loop(ui, game, side="b", send_move_callback=client.send_move, state=state)
    state["running"] = False
    await client.close()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


async def run_ui_loop(ui, game, side, send_move_callback, state):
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
                           curses.KEY_ENTER, 10, 13, 27, ord("q")):
                    loop.call_soon_threadsafe(ui_input_queue.put_nowait, key)
                elif 0 <= key <= 255:
                    # 普通 ASCII 字符（如 q、回车）
                    loop.call_soon_threadsafe(ui_input_queue.put_nowait, key)
                # 其他 keycode（鼠标滚轮等）直接忽略
            except Exception:
                break

    threading.Thread(target=input_thread, daemon=True).start()

    while state["running"]:
        ui.draw(game.board, game.turn, side, game.status)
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
        elif key == ord("\n") or key == curses.KEY_ENTER or key == 10 or key == 13:
            cr, cc = ui.cursor
            if ui.selected is None:
                piece = game.board.piece_at(cr, cc)
                if piece and game.board._is_own_piece(piece) and game.turn == side:
                    ui.selected = (cr, cc)
                    ui.set_valid_targets(_find_targets(game.board, cr, cc))
            else:
                if (cr, cc) in ui.valid_targets:
                    src = ui.selected
                    dst = (cr, cc)
                    ok = game.make_move(*src, *dst)
                    if ok:
                        ui.log(f"INFO move parsed src={src} dst={dst} valid=true")
                        if send_move_callback:
                            await send_move_callback(src, dst)
                    else:
                        ui.log(f"WARN move rejected src={src} dst={dst}")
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
