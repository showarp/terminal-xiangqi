import asyncio
import pytest
from game import Game
from network import GameServer, GameClient
from protocol import sync_message


@pytest.mark.asyncio
async def test_network_sync():
    game = Game()
    server = GameServer(game, port=18765)
    await server.start()

    client_received = []

    def on_sync(fen):
        client_received.append(fen)

    client = GameClient("ws://127.0.0.1:18765", on_sync=on_sync)

    async def run_client():
        await client.connect()

    task = asyncio.create_task(run_client())

    # 等待初始 sync
    for _ in range(50):
        await asyncio.sleep(0.05)
        if client_received:
            break
    assert len(client_received) >= 1

    # Host 走棋：红车 9,0 -> 8,0
    assert game.make_move(9, 0, 8, 0) is True
    await server.broadcast(sync_message(game.to_fen()))

    for _ in range(50):
        await asyncio.sleep(0.05)
        if len(client_received) >= 2:
            break
    assert len(client_received) >= 2

    # Client 走棋：黑卒 3,0 -> 4,0
    await client.send_move((3, 0), (4, 0))

    for _ in range(50):
        await asyncio.sleep(0.05)
        if game.turn == "r":  # server 处理完 client move 后回到红方
            break
    assert game.turn == "r"
    assert game.board.piece_at(4, 0) == "p"

    await client.close()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await server.stop()
