class Board:
    ROWS = 10
    COLS = 9

    INITIAL_FEN = "rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/P1P1P1P1P/1C5C1/9/RNBAKABNR r"

    def __init__(self):
        self.grid = [[None for _ in range(self.COLS)] for _ in range(self.ROWS)]
        self.turn = "r"
        self._load_fen(self.INITIAL_FEN)

    @classmethod
    def from_fen(cls, fen: str):
        b = cls.__new__(cls)
        b.grid = [[None for _ in range(cls.COLS)] for _ in range(cls.ROWS)]
        b._load_fen(fen)
        return b

    def _load_fen(self, fen: str):
        board_part, turn = fen.strip().split()
        rows = board_part.split("/")
        for r, row_str in enumerate(rows):
            c = 0
            for ch in row_str:
                if ch.isdigit():
                    c += int(ch)
                else:
                    self.grid[r][c] = ch
                    c += 1
        self.turn = turn

    def to_fen(self) -> str:
        rows = []
        for r in range(self.ROWS):
            row_str = ""
            empty = 0
            for c in range(self.COLS):
                p = self.grid[r][c]
                if p is None:
                    empty += 1
                else:
                    if empty:
                        row_str += str(empty)
                        empty = 0
                    row_str += p
            if empty:
                row_str += str(empty)
            rows.append(row_str)
        return "/".join(rows) + " " + self.turn

    def piece_at(self, row: int, col: int):
        return self.grid[row][col]

    def is_inside(self, row: int, col: int) -> bool:
        return 0 <= row < self.ROWS and 0 <= col < self.COLS

    def is_legal_move(self, src_row, src_col, dst_row, dst_col) -> bool:
        if not self.is_inside(dst_row, dst_col):
            return False
        piece = self.grid[src_row][src_col]
        if piece is None:
            return False
        if not self._is_own_piece(piece):
            return False
        target = self.grid[dst_row][dst_col]
        if target is not None and self._same_side(piece, target):
            return False
        method = getattr(self, f"_check_{piece.lower()}", None)
        if method is None:
            return False
        if not method(piece, src_row, src_col, dst_row, dst_col):
            return False
        # 模拟走子，检查是否导致自己被将军或将帅照面
        original_dst = self.grid[dst_row][dst_col]
        self.grid[dst_row][dst_col] = piece
        self.grid[src_row][src_col] = None
        side = self._side(piece)
        in_check = self.is_in_check(side)
        facing = self._kings_facing()
        self.grid[src_row][src_col] = piece
        self.grid[dst_row][dst_col] = original_dst
        return not in_check and not facing

    def _kings_facing(self):
        r_pos = self.king_position("r")
        b_pos = self.king_position("b")
        if r_pos is None or b_pos is None:
            return False
        rr, rc = r_pos
        br, bc = b_pos
        if rc != bc:
            return False
        start, end = sorted([rr, br])
        for r in range(start + 1, end):
            if self.grid[r][rc] is not None:
                return False
        return True

    def _is_own_piece(self, piece: str) -> bool:
        return (self.turn == "r" and piece.isupper()) or (self.turn == "b" and piece.islower())

    def _same_side(self, a: str, b: str) -> bool:
        return (a.isupper() and b.isupper()) or (a.islower() and b.islower())

    def _side(self, piece: str) -> str:
        return "r" if piece.isupper() else "b"

    # 车
    def _check_r(self, piece, sr, sc, dr, dc):
        return self._straight_move(sr, sc, dr, dc)

    # 马
    def _check_n(self, piece, sr, sc, dr, dc):
        drow = abs(dr - sr)
        dcol = abs(dc - sc)
        if not ((drow == 2 and dcol == 1) or (drow == 1 and dcol == 2)):
            return False
        if drow == 2:
            br = sr + (1 if dr > sr else -1)
            if self.grid[br][sc] is not None:
                return False
        else:
            bc = sc + (1 if dc > sc else -1)
            if self.grid[sr][bc] is not None:
                return False
        return True

    # 象/相
    def _check_b(self, piece, sr, sc, dr, dc):
        drow = abs(dr - sr)
        dcol = abs(dc - sc)
        if drow != 2 or dcol != 2:
            return False
        if piece.isupper():  # 红相
            if dr < 5:
                return False
        else:
            if dr > 4:
                return False
        br = sr + (1 if dr > sr else -1)
        bc = sc + (1 if dc > sc else -1)
        if self.grid[br][bc] is not None:
            return False
        return True

    # 士/仕
    def _check_a(self, piece, sr, sc, dr, dc):
        drow = abs(dr - sr)
        dcol = abs(dc - sc)
        if drow != 1 or dcol != 1:
            return False
        if piece.isupper():
            return 7 <= dr <= 9 and 3 <= dc <= 5
        else:
            return 0 <= dr <= 2 and 3 <= dc <= 5

    # 将/帅
    def _check_k(self, piece, sr, sc, dr, dc):
        drow = abs(dr - sr)
        dcol = abs(dc - sc)
        if drow + dcol != 1:
            return False
        if piece.isupper():
            return 7 <= dr <= 9 and 3 <= dc <= 5
        else:
            return 0 <= dr <= 2 and 3 <= dc <= 5

    # 炮
    def _check_c(self, piece, sr, sc, dr, dc):
        if not self._straight_line(sr, sc, dr, dc):
            return False
        count = self._count_between(sr, sc, dr, dc)
        target = self.grid[dr][dc]
        if target is None:
            return count == 0
        else:
            return count == 1

    # 兵/卒
    def _check_p(self, piece, sr, sc, dr, dc):
        drow = dr - sr
        dcol = dc - sc

        # 兵只能走一格
        if abs(drow) + abs(dcol) != 1:
            return False

        if piece.isupper():  # 红兵向上（行号减小）
            # 未过河：只能前进
            if sr > 4:
                return drow == -1 and dcol == 0
            # 已过河：可以前进或横走，不能后退
            return drow == -1 or (drow == 0 and abs(dcol) == 1)
        else:  # 黑卒向下（行号增大）
            if sr < 5:
                return drow == 1 and dcol == 0
            return drow == 1 or (drow == 0 and abs(dcol) == 1)

    def _straight_move(self, sr, sc, dr, dc):
        if not self._straight_line(sr, sc, dr, dc):
            return False
        return self._count_between(sr, sc, dr, dc) == 0

    def _straight_line(self, sr, sc, dr, dc):
        return (sr == dr) != (sc == dc)

    def _count_between(self, sr, sc, dr, dc):
        count = 0
        if sr == dr:
            step = 1 if dc > sc else -1
            for c in range(sc + step, dc, step):
                if self.grid[sr][c] is not None:
                    count += 1
        else:
            step = 1 if dr > sr else -1
            for r in range(sr + step, dr, step):
                if self.grid[r][sc] is not None:
                    count += 1
        return count

    def king_position(self, side: str):
        king = "K" if side == "r" else "k"
        for r in range(self.ROWS):
            for c in range(self.COLS):
                if self.grid[r][c] == king:
                    return (r, c)
        return None

    def is_in_check(self, side: str) -> bool:
        king_pos = self.king_position(side)
        if king_pos is None:
            return False
        kr, kc = king_pos
        opponent = "b" if side == "r" else "r"
        for r in range(self.ROWS):
            for c in range(self.COLS):
                p = self.grid[r][c]
                if p is not None and self._side(p) == opponent:
                    old_turn = self.turn
                    self.turn = opponent
                    legal = self.is_legal_move(r, c, kr, kc)
                    self.turn = old_turn
                    if legal:
                        return True
        return False

    def is_checkmate(self, side: str) -> bool:
        if not self.is_in_check(side):
            return False
        return len(self._all_legal_moves(side)) == 0

    def _all_legal_moves(self, side: str):
        moves = []
        for sr in range(self.ROWS):
            for sc in range(self.COLS):
                p = self.grid[sr][sc]
                if p is not None and self._side(p) == side:
                    for dr in range(self.ROWS):
                        for dc in range(self.COLS):
                            old_turn = self.turn
                            self.turn = side
                            if self.is_legal_move(sr, sc, dr, dc):
                                moves.append(((sr, sc), (dr, dc)))
                            self.turn = old_turn
        return moves
