import json


def encode(message: dict) -> str:
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))


def decode(raw: str) -> dict:
    return json.loads(raw)


def join_message(side: str):
    return {"type": "join", "side": side}


def ready_message(side: str):
    return {"type": "ready", "side": side}


def start_message():
    return {"type": "start"}


def move_message(src, dst):
    return {"type": "move", "from": list(src), "to": list(dst)}


def sync_message(fen: str, turn: str, status: str, undo_counts: dict):
    return {
        "type": "sync",
        "board": fen,
        "turn": turn,
        "status": status,
        "undo_counts": undo_counts,
    }


def chat_message(text: str, from_side: str):
    return {"type": "chat", "text": text, "from": from_side}


def error_message(message: str):
    return {"type": "error", "message": message}


def undo_message():
    return {"type": "undo"}
