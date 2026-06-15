from board import Board


class Game:
    def __init__(self, fen=None):
        self.board = Board.from_fen(fen) if fen else Board()
        self.status = "playing"  # playing, red_win, black_win, draw
        self.winner = None
        self.history = []
        self.undo_counts = {"r": 3, "b": 3}

    @property
    def turn(self):
        return self.board.turn

    def make_move(self, src_row, src_col, dst_row, dst_col):
        if self.status != "playing":
            return False
        if not self.board.is_legal_move(src_row, src_col, dst_row, dst_col):
            return False
        piece = self.board.grid[src_row][src_col]
        captured = self.board.grid[dst_row][dst_col]
        self.board.grid[dst_row][dst_col] = piece
        self.board.grid[src_row][src_col] = None
        self.board.turn = "b" if self.board.turn == "r" else "r"
        self.history.append({
            "from": [src_row, src_col],
            "to": [dst_row, dst_col],
            "piece": piece,
            "captured": captured,
        })
        self._check_end()
        return True

    def _check_end(self):
        current = self.board.turn
        if self.board.is_checkmate(current):
            self.status = "red_win" if current == "b" else "black_win"
            self.winner = "r" if current == "b" else "b"

    def undo(self):
        if not self.history:
            return False
        last = self.history.pop()
        sr, sc = last["from"]
        dr, dc = last["to"]
        self.board.grid[sr][sc] = last["piece"]
        self.board.grid[dr][dc] = last["captured"]
        # 恢复回合到走子前的一方
        self.board.turn = "b" if self.board.turn == "r" else "r"
        self.status = "playing"
        self.winner = None
        return True

    def to_fen(self):
        return self.board.to_fen()

    def sync_from_fen(self, fen: str, undo_counts: dict = None):
        self.board = Board.from_fen(fen)
        self.status = "playing"
        self.winner = None
        if undo_counts is not None:
            self.undo_counts = dict(undo_counts)
