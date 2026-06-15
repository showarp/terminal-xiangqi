import asyncio
import pytest
from game import Game
from network import GameServer, GameClient


@pytest.mark.asyncio
async def test_two_clients_ready_and_move():
    game = Game()
    server = GameServer(game, port=18765)
    await server.start()

    red_syncs = []
    black_syncs = []
    red_started = []
    black_started = []
    red_errors = []
    black_errors = []

    def on_red_sync(fen, turn, status, undo_counts):
        red_syncs.append((fen, turn, status, undo_counts))

    def on_black_sync(fen, turn, status, undo_counts):
        black_syncs.append((fen, turn, status, undo_counts))

    def on_red_start():
        red_started.append(True)

    def on_black_start():
        black_started.append(True)

    def on_red_error(message):
        red_errors.append(message)

    def on_black_error(message):
        black_errors.append(message)

    red = GameClient("ws://127.0.0.1:18765", side="r", on_sync=on_red_sync,
                     on_start=on_red_start, on_error=on_red_error)
    black = GameClient("ws://127.0.0.1:18765", side="b", on_sync=on_black_sync,
                       on_start=on_black_start, on_error=on_black_error)

    async def run_client(client):
        await client.connect()

    red_task = asyncio.create_task(run_client(red))
    black_task = asyncio.create_task(run_client(black))

    # 等待初始 sync
    for _ in range(50):
        await asyncio.sleep(0.05)
        if len(red_syncs) >= 1 and len(black_syncs) >= 1:
            break
    assert len(red_syncs) >= 1
    assert len(black_syncs) >= 1

    # 双方都 ready
    await red.send_ready()
    await black.send_ready()

    for _ in range(50):
        await asyncio.sleep(0.05)
        if red_started and black_started:
            break
    assert red_started
    assert black_started

    # 红方走棋：9,0 -> 8,0
    await red.send_move((9, 0), (8, 0))

    for _ in range(50):
        await asyncio.sleep(0.05)
        if len(black_syncs) >= 2:
            break
    assert len(black_syncs) >= 2
    assert game.turn == "b"
    assert game.board.piece_at(8, 0) == "R"

    # 黑方走棋：3,0 -> 4,0
    await black.send_move((3, 0), (4, 0))

    for _ in range(50):
        await asyncio.sleep(0.05)
        if len(red_syncs) >= 2:
            break
    assert len(red_syncs) >= 2
    assert game.turn == "r"
    assert game.board.piece_at(4, 0) == "p"

    # 非法走棋：红方尝试移动黑卒
    await red.send_move((4, 0), (5, 0))

    for _ in range(20):
        await asyncio.sleep(0.05)
    assert red_errors

    await red.close()
    await black.close()
    red_task.cancel()
    black_task.cancel()
    try:
        await red_task
    except asyncio.CancelledError:
        pass
    try:
        await black_task
    except asyncio.CancelledError:
        pass
    await server.stop()


@pytest.mark.asyncio
async def test_undo_syncs_counts():
    game = Game()
    server = GameServer(game, port=18766)
    await server.start()

    red_syncs = []
    black_syncs = []

    def on_red_sync(fen, turn, status, undo_counts):
        red_syncs.append(undo_counts)

    def on_black_sync(fen, turn, status, undo_counts):
        black_syncs.append(undo_counts)

    red = GameClient("ws://127.0.0.1:18766", side="r", on_sync=on_red_sync)
    black = GameClient("ws://127.0.0.1:18766", side="b", on_sync=on_black_sync)

    async def run_client(client):
        await client.connect()

    red_task = asyncio.create_task(run_client(red))
    black_task = asyncio.create_task(run_client(black))

    for _ in range(50):
        await asyncio.sleep(0.05)
        if red_syncs and black_syncs:
            break

    await red.send_ready()
    await black.send_ready()

    for _ in range(50):
        await asyncio.sleep(0.05)
        if len(red_syncs) >= 2 and len(black_syncs) >= 2:
            break

    # 红方走棋
    await red.send_move((9, 0), (8, 0))
    for _ in range(50):
        await asyncio.sleep(0.05)
        if len(red_syncs) >= 3:
            break

    # 黑方请求悔棋（撤销红方上一步，消耗红方次数）
    await black.send_undo()
    for _ in range(50):
        await asyncio.sleep(0.05)
        if len(red_syncs) >= 4:
            break

    assert red_syncs[-1] == {"r": 2, "b": 3}

    await red.close()
    await black.close()
    red_task.cancel()
    black_task.cancel()
    try:
        await red_task
    except asyncio.CancelledError:
        pass
    try:
        await black_task
    except asyncio.CancelledError:
        pass
    await server.stop()


@pytest.mark.asyncio
async def test_chat_broadcast():
    game = Game()
    server = GameServer(game, port=18767)
    await server.start()

    black_chats = []

    def on_black_chat(text, from_side):
        black_chats.append((text, from_side))

    red = GameClient("ws://127.0.0.1:18767", side="r")
    black = GameClient("ws://127.0.0.1:18767", side="b", on_chat=on_black_chat)

    async def run_client(client):
        await client.connect()

    red_task = asyncio.create_task(run_client(red))
    black_task = asyncio.create_task(run_client(black))

    for _ in range(50):
        await asyncio.sleep(0.05)
        if red.connected and black.connected:
            break

    await red.send_chat("hello")

    for _ in range(50):
        await asyncio.sleep(0.05)
        if black_chats:
            break

    assert black_chats == [("hello", "r")]

    await red.close()
    await black.close()
    red_task.cancel()
    black_task.cancel()
    try:
        await red_task
    except asyncio.CancelledError:
        pass
    try:
        await black_task
    except asyncio.CancelledError:
        pass
    await server.stop()
