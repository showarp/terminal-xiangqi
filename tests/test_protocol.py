from protocol import encode, decode


def test_encode_move():
    msg = {"type": "move", "from": [7, 1], "to": [7, 4]}
    assert encode(msg) == '{"type":"move","from":[7,1],"to":[7,4]}'


def test_decode_move():
    raw = '{"type": "move", "from": [7, 1], "to": [7, 4]}'
    assert decode(raw) == {"type": "move", "from": [7, 1], "to": [7, 4]}
