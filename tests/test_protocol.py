from protocol import encode, decode, join_message, ready_message, start_message
from protocol import sync_message, chat_message, move_message, undo_message, error_message


def test_encode_move():
    msg = {"type": "move", "from": [7, 1], "to": [7, 4]}
    assert encode(msg) == '{"type":"move","from":[7,1],"to":[7,4]}'


def test_decode_move():
    raw = '{"type": "move", "from": [7, 1], "to": [7, 4]}'
    assert decode(raw) == {"type": "move", "from": [7, 1], "to": [7, 4]}


def test_join_message():
    assert encode(join_message("b")) == '{"type":"join","side":"b"}'


def test_ready_message():
    assert encode(ready_message("r")) == '{"type":"ready","side":"r"}'


def test_start_message():
    assert encode(start_message()) == '{"type":"start"}'


def test_sync_message():
    msg = sync_message("fen", "r", "playing", {"r": 3, "b": 3})
    assert decode(encode(msg)) == msg


def test_chat_message():
    assert encode(chat_message("hi", "r")) == '{"type":"chat","text":"hi","from":"r"}'


def test_error_message():
    assert encode(error_message("bad")) == '{"type":"error","message":"bad"}'


def test_undo_message():
    assert encode(undo_message()) == '{"type":"undo"}'
