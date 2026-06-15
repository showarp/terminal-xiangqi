import json


def encode(message: dict) -> str:
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))


def decode(raw: str) -> dict:
    return json.loads(raw)


def join_message(side: str):
    return {"type": "join", "side": side}


def move_message(src, dst):
    return {"type": "move", "from": src, "to": dst}


def sync_message(fen: str):
    return {"type": "sync", "board": fen}


def error_message(message: str):
    return {"type": "error", "message": message}
