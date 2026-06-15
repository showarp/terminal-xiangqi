# 终端象棋（上班摸鱼版）实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现一个零成本、可和朋友跨网络联机的终端中国象棋，界面伪装成终端调试输出，适合上班摸鱼使用。

**Architecture:** 单 Python 程序同时作为红方主机和黑方客户端。主机本地启动 `asyncio` WebSocket 服务，通过 Cloudflare Tunnel 暴露公网 URL；客户端连接 URL 后对弈。界面用 `curses` 分窗渲染棋盘、伪装状态栏和滚动日志。棋局规则、网络协议、界面渲染按责任拆分到独立文件。

**Tech Stack:** Python 3.8+, `websockets`, `curses`, `cloudflared`（可选，用于公网联机）。

---

## 项目文件结构

```
终端象棋/
├── main.py              # 程序入口与启动菜单
├── board.py             # 棋盘数据结构与象棋规则校验
├── game.py              # 对局状态管理（回合、胜负、历史）
├── protocol.py          # JSON 消息定义与序列化/反序列化
├── network.py           # WebSocket 服务端与客户端
├── cloudflare.py        # cloudflared 子进程管理与 URL 解析
├── ui.py                # curses 界面渲染（棋盘、状态栏、日志）
├── debug.py             # 伪装 debug 信息生成器
├── tests/
│   ├── test_board.py    # 棋盘与规则单元测试
│   ├── test_protocol.py # 协议序列化测试
│   └── test_game.py     # 对局状态测试
├── requirements.txt     # Python 依赖
└── README.md            # 使用说明
```

---

## Task 1: 项目初始化与依赖

**Files:**
- Create: `requirements.txt`
- Create: `tests/__init__.py`
- Modify: `.gitignore`（如果存在）

- [ ] **Step 1: 创建 requirements.txt**

```text
websockets>=12.0
```

- [ ] **Step 2: 创建 tests 包**

```bash
mkdir -p tests
```

- [ ] **Step 3: 安装依赖并验证 Python 版本**

Run: `python3 --version && pip install -r requirements.txt`
Expected: Python >= 3.8, websockets installed successfully.

- [ ] **Step 4: 提交**

```bash
git add requirements.txt tests/__init__.py
if [ -f .gitignore ]; then git add .gitignore; fi
git commit -m "chore: init project with websockets dependency"
```

---

## Task 2: 棋盘表示与基础数据结构

**Files:**
- Create: `board.py`
- Test: `tests/test_board.py`

- [ ] **Step 1: 编写失败测试——棋盘初始化和 FEN 解析**

```python
from board import Board

def test_initial_board_fen():
    b = Board()
    assert b.to_fen() == "rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/P1P1P1P1P/1C5C1/9/RNBAKABNR r"

def test_board_from_fen():
    fen = "rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/P1P1P1P1P/1C5C1/9/RNBAKABNR r"
    b = Board.from_fen(fen)
    assert b.piece_at(0, 0) == "r"
    assert b.piece_at(9, 8) == "R"
    assert b.turn == "r"
```

Run: `pytest tests/test_board.py::test_initial_board_fen -v`
Expected: FAIL - Board not defined

- [ ] **Step 2: 实现棋盘类**

```python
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
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_board.py -v`
Expected: PASS

- [ ] **Step 4: 提交**

```bash
git add board.py tests/test_board.py
if [ -f .gitignore ]; then git add .gitignore; fi
git commit -m "feat: add board representation with FEN support"
```

---

## Task 3: 中国象棋规则校验

**Files:**
- Modify: `board.py`
- Test: `tests/test_board.py`

- [ ] **Step 1: 编写失败测试——基本走法合法性**

```python
from board import Board

def test_legal_moves_for_chariot():
    b = Board()  # 红方车在 (9,0)
    # 红车从 (9,0) 向前走一步到 (8,0)
    assert b.is_legal_move(9, 0, 8, 0) is True
    # 红车不能吃自己人 (9,1) 的马
    assert b.is_legal_move(9, 0, 9, 1) is False

def test_horse_move_blocked():
    # 马被别腿：红马 (9,1)，前方 (8,1) 有兵，无法跳到 (7,0) 或 (7,2)
    fen = "rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/P1P1P1P1P/1C5C1/9/RNBAKABNR r"
    b = Board.from_fen(fen)
    assert b.is_legal_move(9, 1, 7, 0) is False
    assert b.is_legal_move(9, 1, 7, 2) is False

def test_cannon_capture_requires_screen():
    # 炮吃子必须隔一个子，初始红炮 (7,1) 不能吃黑卒 (3,1)
    b = Board()
    assert b.is_legal_move(7, 1, 3, 1) is False
```

Run: `pytest tests/test_board.py -v`
Expected: FAIL - is_legal_move not defined

- [ ] **Step 2: 实现规则校验**

在 `board.py` 的 `Board` 类中追加方法：

```python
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
        return method(piece, src_row, src_col, dst_row, dst_col)

    def _is_own_piece(self, piece: str) -> bool:
        return (self.turn == "r" and piece.isupper()) or (self.turn == "b" and piece.islower())

    def _same_side(self, a: str, b: str) -> bool:
        return (a.isupper() and b.isupper()) or (a.islower() and b.islower())

    def _check_r(self, piece, sr, sc, dr, dc):
        return self._straight_move(sr, sc, dr, dc)

    def _check_n(self, piece, sr, sc, dr, dc):
        # 马走日
        drow = abs(dr - sr)
        dcol = abs(dc - sc)
        if not ((drow == 2 and dcol == 1) or (drow == 1 and dcol == 2)):
            return False
        # 别马腿
        if drow == 2:
            br = sr + (1 if dr > sr else -1)
            if self.grid[br][sc] is not None:
                return False
        else:
            bc = sc + (1 if dc > sc else -1)
            if self.grid[sr][bc] is not None:
                return False
        return True

    def _check_b(self, piece, sr, sc, dr, dc):
        # 象/相 田字，不能过河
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
        # 塞象眼
        br = sr + (1 if dr > sr else -1)
        bc = sc + (1 if dc > sc else -1)
        if self.grid[br][bc] is not None:
            return False
        return True

    def _check_a(self, piece, sr, sc, dr, dc):
        # 士/仕 斜向一格，九宫
        drow = abs(dr - sr)
        dcol = abs(dc - sc)
        if drow != 1 or dcol != 1:
            return False
        if piece.isupper():
            return 7 <= dr <= 9 and 3 <= dc <= 5
        else:
            return 0 <= dr <= 2 and 3 <= dc <= 5

    def _check_k(self, piece, sr, sc, dr, dc):
        # 将/帅 直线一格，九宫
        drow = abs(dr - sr)
        dcol = abs(dc - sc)
        if not ((drow == 1 and dcol == 0) or (drow == 0 and dcol == 1)):
            # 将帅照面
            if dcol == 0 and self._facing_kings(sr, sc, dr, dc):
                return True
            return False
        if piece.isupper():
            return 7 <= dr <= 9 and 3 <= dc <= 5
        else:
            return 0 <= dr <= 2 and 3 <= dc <= 5

    def _facing_kings(self, sr, sc, dr, dc):
        # 同一列，中间无子
        if sc != dc:
            return False
        start, end = sorted([sr, dr])
        for r in range(start + 1, end):
            if self.grid[r][sc] is not None:
                return False
        return (self.grid[sr][sc].lower() == "k" and self.grid[dr][dc].lower() == "k")

    def _check_c(self, piece, sr, sc, dr, dc):
        # 炮
        if not self._straight_line(sr, sc, dr, dc):
            return False
        count = self._count_between(sr, sc, dr, dc)
        target = self.grid[dr][dc]
        if target is None:
            return count == 0
        else:
            return count == 1

    def _check_p(self, piece, sr, sc, dr, dc):
        # 兵/卒
        drow = dr - sr
        dcol = dc - sc
        if piece.isupper():  # 红兵向上
            if not (drow < 0 and dcol == 0):
                if not (abs(dcol) == 1 and drow == 0 and sr <= 4):
                    return False
        else:
            if not (drow > 0 and dcol == 0):
                if not (abs(dcol) == 1 and drow == 0 and sr >= 5):
                    return False
        return True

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
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_board.py -v`
Expected: PASS

- [ ] **Step 4: 提交**

```bash
git add board.py tests/test_board.py
git commit -m "feat: implement xiangqi movement rules"
```

---

## Task 4: 将军检测与胜负判定

**Files:**
- Modify: `board.py`
- Test: `tests/test_board.py`

- [ ] **Step 1: 编写失败测试**

```python
from board import Board

def test_find_king_positions():
    b = Board()
    assert b.king_position("r") == (9, 4)
    assert b.king_position("b") == (0, 4)

def test_is_in_check():
    # 简单局面：红帅 (9,4)，黑车 (0,4) 将军
    fen = "4k4/9/9/9/9/9/9/9/9/4R4 r"
    b = Board.from_fen(fen)
    assert b.is_in_check("b") is True

def test_checkmate_simple():
    fen = "4k4/4R4/9/9/9/9/9/9/9/9 b"
    b = Board.from_fen(fen)
    assert b.is_checkmate("b") is True
```

Run: `pytest tests/test_board.py -v`
Expected: FAIL

- [ ] **Step 2: 实现将军与胜负检测**

在 `Board` 类中追加：

```python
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

    def _side(self, piece: str) -> str:
        return "r" if piece.isupper() else "b"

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
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_board.py -v`
Expected: PASS

- [ ] **Step 4: 提交**

```bash
git add board.py tests/test_board.py
git commit -m "feat: add check and checkmate detection"
```

---

## Task 5: 对局状态管理

**Files:**
- Create: `game.py`
- Test: `tests/test_game.py`

- [ ] **Step 1: 编写失败测试**

```python
from game import Game

def test_game_initial_turn():
    g = Game()
    assert g.turn == "r"
    assert g.status == "playing"

def test_game_make_move():
    g = Game()
    # 红车从 (9,0) 到 (8,0)
    assert g.make_move(9, 0, 8, 0) is True
    assert g.turn == "b"

def test_game_invalid_move():
    g = Game()
    assert g.make_move(9, 0, 9, 1) is False
    assert g.turn == "r"
```

Run: `pytest tests/test_game.py -v`
Expected: FAIL - Game not defined

- [ ] **Step 2: 实现 Game 类**

```python
from board import Board

class Game:
    def __init__(self, fen=None):
        self.board = Board.from_fen(fen) if fen else Board()
        self.status = "playing"  # playing, red_win, black_win, draw
        self.winner = None
        self.history = []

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

    def to_fen(self):
        return self.board.to_fen()

    def sync_from_fen(self, fen: str):
        self.board = Board.from_fen(fen)
        self.status = "playing"
        self.winner = None
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_game.py -v`
Expected: PASS

- [ ] **Step 4: 提交**

```bash
git add game.py tests/test_game.py
git commit -m "feat: add game state management"
```

---

## Task 6: JSON 协议定义

**Files:**
- Create: `protocol.py`
- Test: `tests/test_protocol.py`

- [ ] **Step 1: 编写失败测试**

```python
from protocol import encode, decode

def test_encode_move():
    msg = {"type": "move", "from": [7, 1], "to": [7, 4]}
    assert encode(msg) == '{"type": "move", "from": [7, 1], "to": [7, 4]}'

def test_decode_move():
    raw = '{"type": "move", "from": [7, 1], "to": [7, 4]}'
    assert decode(raw) == {"type": "move", "from": [7, 1], "to": [7, 4]}
```

Run: `pytest tests/test_protocol.py -v`
Expected: FAIL

- [ ] **Step 2: 实现协议函数**

```python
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
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_protocol.py -v`
Expected: PASS

- [ ] **Step 4: 提交**

```bash
git add protocol.py tests/test_protocol.py
git commit -m "feat: add JSON message protocol"
```

---

## Task 7: 伪装 Debug 信息生成器

**Files:**
- Create: `debug.py`
- Test: `tests/test_debug.py`（可选，简单断言即可）

- [ ] **Step 1: 实现 debug 信息生成**

```python
import random

DEBUG_LINES = [
    "DEBUG thread_pool.size={size} queue={queue}",
    "INFO worker-{id} heartbeat=ok latency={latency}ms",
    "DEBUG conn=established peer={peer} fd={fd}",
    "INFO scheduler tick={tick} jobs={jobs}",
    "DEBUG cache.hit_ratio={ratio} entries={entries}",
    "INFO request_id={rid} status=200 len={length}",
    "DEBUG gc.heap={heap}MB pause={pause}ms",
]

class DebugFeed:
    def __init__(self):
        self.counter = 0

    def next(self) -> str:
        self.counter += 1
        template = random.choice(DEBUG_LINES)
        return template.format(
            size=random.randint(4, 32),
            queue=random.randint(0, 8),
            id=random.randint(1, 5),
            latency=random.randint(12, 120),
            peer=f"10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}",
            fd=random.randint(10, 200),
            tick=self.counter,
            jobs=random.randint(0, 4),
            ratio=round(random.uniform(0.7, 0.99), 2),
            entries=random.randint(100, 9999),
            rid=f"req-{random.randint(1000, 9999)}",
            length=random.randint(64, 4096),
            heap=random.randint(64, 512),
            pause=random.randint(1, 20),
        )

    def status_lines(self, count: int = 4) -> list:
        return [self.next() for _ in range(count)]
```

- [ ] **Step 2: 写简单测试**

```python
from debug import DebugFeed

def test_debug_feed():
    feed = DebugFeed()
    line = feed.next()
    assert "DEBUG" in line or "INFO" in line
    assert len(feed.status_lines(4)) == 4
```

Run: `pytest tests/test_debug.py -v`
Expected: PASS

- [ ] **Step 3: 提交**

```bash
git add debug.py tests/test_debug.py
git commit -m "feat: add camouflage debug log generator"
```

---

## Task 8: curses 界面渲染

**Files:**
- Create: `ui.py`

- [ ] **Step 1: 实现 UI 类**

```python
import curses
from debug import DebugFeed

PIECE_NAMES = {
    "R": "車", "N": "馬", "B": "相", "A": "仕", "K": "帥",
    "C": "砲", "P": "兵",
    "r": "車", "n": "馬", "b": "象", "a": "士", "k": "將",
    "c": "炮", "p": "卒",
}

class UI:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.feed = DebugFeed()
        self.logs = []
        self.cursor = (9, 4)
        self.selected = None
        self.valid_targets = []
        curses.curs_set(0)
        self._init_colors()

    def _init_colors(self):
        curses.start_color()
        curses.init_pair(1, curses.COLOR_WHITE, curses.COLOR_BLACK)    # 黑方
        curses.init_pair(2, curses.COLOR_YELLOW, curses.COLOR_BLACK)   # 红方（低调黄/灰）
        curses.init_pair(3, curses.COLOR_CYAN, curses.COLOR_BLACK)     # 高亮
        curses.init_pair(4, curses.COLOR_GREEN, curses.COLOR_BLACK)    # 可落子点

    def log(self, message: str):
        self.logs.append(message)
        if len(self.logs) > 50:
            self.logs.pop(0)

    def draw(self, board, side, status=""):
        self.stdscr.clear()
        height, width = self.stdscr.getmaxyx()
        self._draw_board(board, 1, 1)
        self._draw_status(1, 28, side, status)
        self._draw_logs(height - 12, 1, width - 2)
        self.stdscr.refresh()

    def _draw_board(self, board, top, left):
        for r in range(board.ROWS):
            row_y = top + r * 2
            for c in range(board.COLS):
                col_x = left + c * 4
                piece = board.piece_at(r, c)
                is_cursor = (r, c) == self.cursor
                is_selected = self.selected == (r, c)
                is_target = (r, c) in self.valid_targets
                attr = curses.color_pair(1)
                if piece:
                    color = 2 if piece.isupper() else 1
                    attr = curses.color_pair(color)
                if is_cursor or is_selected:
                    attr = curses.color_pair(3) | curses.A_BOLD
                elif is_target:
                    attr = curses.color_pair(4)
                ch = PIECE_NAMES.get(piece, "·") if piece else "·"
                if is_target and piece is None:
                    ch = "."
                self.stdscr.addstr(row_y, col_x, ch, attr)
                # 画格子线
                if c < board.COLS - 1:
                    self.stdscr.addstr(row_y, col_x + 2, "—")
                if r < board.ROWS - 1:
                    self.stdscr.addstr(row_y + 1, col_x, "｜")

    def _draw_status(self, top, left, side, status):
        lines = self.feed.status_lines(4)
        lines.insert(0, f"side={side} status={status}")
        for i, line in enumerate(lines):
            self.stdscr.addstr(top + i, left, line[:40])

    def _draw_logs(self, top, left, width):
        self.stdscr.addstr(top, left, "─" * width)
        visible = self.logs[-6:]
        for i, line in enumerate(visible):
            self.stdscr.addstr(top + 1 + i, left, line[-width:])

    def move_cursor(self, dr, dc, board):
        nr = max(0, min(board.ROWS - 1, self.cursor[0] + dr))
        nc = max(0, min(board.COLS - 1, self.cursor[1] + dc))
        self.cursor = (nr, nc)

    def set_valid_targets(self, targets):
        self.valid_targets = targets

    def clear_selection(self):
        self.selected = None
        self.valid_targets = []
```

- [ ] **Step 2: 提交**

```bash
git add ui.py
git commit -m "feat: add curses-based game UI"
```

---

## Task 9: WebSocket 网络层

**Files:**
- Create: `network.py`
- Test: 手动测试（集成测试）

- [ ] **Step 1: 实现服务端和客户端**

```python
import asyncio
import websockets
from protocol import encode, decode, move_message, sync_message

class GameServer:
    def __init__(self, game, host="127.0.0.1", port=8765):
        self.game = game
        self.host = host
        self.port = port
        self.client = None
        self.server = None

    async def handler(self, websocket):
        if self.client is not None:
            await websocket.send(encode({"type": "error", "message": "room full"}))
            return
        self.client = websocket
        await websocket.send(encode(sync_message(self.game.to_fen())))
        async for message in websocket:
            await self._handle_message(message)

    async def _handle_message(self, raw):
        try:
            msg = decode(raw)
        except Exception:
            return
        if msg.get("type") == "move":
            src = tuple(msg["from"])
            dst = tuple(msg["to"])
            self.game.make_move(*src, *dst)
            if self.client:
                await self.client.send(encode(sync_message(self.game.to_fen())))

    async def start(self):
        self.server = await websockets.serve(self.handler, self.host, self.port)

    async def stop(self):
        if self.client:
            await self.client.close()
        if self.server:
            self.server.close()
            await self.server.wait_closed()

class GameClient:
    def __init__(self, url, on_sync=None):
        self.url = url
        self.on_sync = on_sync
        self.websocket = None

    async def connect(self):
        self.websocket = await websockets.connect(self.url)
        async for message in self.websocket:
            await self._handle_message(message)

    async def _handle_message(self, raw):
        try:
            msg = decode(raw)
        except Exception:
            return
        if msg.get("type") == "sync" and self.on_sync:
            self.on_sync(msg["board"])
        elif msg.get("type") == "error":
            print(f"server error: {msg.get('message')}")

    async def send_move(self, src, dst):
        if self.websocket:
            await self.websocket.send(encode(move_message(list(src), list(dst))))

    async def close(self):
        if self.websocket:
            await self.websocket.close()
```

- [ ] **Step 2: 提交**

```bash
git add network.py
git commit -m "feat: add WebSocket server and client"
```

---

## Task 10: Cloudflare Tunnel 集成

**Files:**
- Create: `cloudflare.py`
- Test: 手动测试

- [ ] **Step 1: 实现 tunnel 管理**

```python
import shutil
import subprocess
import re
import asyncio

class CloudflareTunnel:
    def __init__(self, local_port: int):
        self.local_port = local_port
        self.process = None
        self.url = None

    def is_available(self) -> bool:
        return shutil.which("cloudflared") is not None

    async def start(self):
        if not self.is_available():
            raise RuntimeError("cloudflared not found in PATH")
        cmd = ["cloudflared", "tunnel", "--url", f"ws://127.0.0.1:{self.local_port}"]
        self.process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        while True:
            line = await self.process.stderr.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="ignore")
            m = re.search(r"https://[a-z0-9\-]+\.trycloudflare\.com", text)
            if m:
                self.url = m.group(0).replace("https://", "wss://")
                return self.url

    async def stop(self):
        if self.process:
            self.process.terminate()
            await self.process.wait()
```

- [ ] **Step 2: 提交**

```bash
git add cloudflare.py
git commit -m "feat: add Cloudflare Tunnel integration"
```

---

## Task 11: 主程序与启动菜单

**Files:**
- Create: `main.py`
- Modify: `ui.py`（如需要调整主循环接口）

- [ ] **Step 1: 实现主程序**

```python
import asyncio
import curses
import threading
import sys

from game import Game
from network import GameServer, GameClient
from cloudflare import CloudflareTunnel
from ui import UI
from debug import DebugFeed

PORT = 8765

async def host_game(ui):
    game = Game()
    server = GameServer(game, port=PORT)
    await server.start()
    ui.log("INFO local websocket server started")

    tunnel = CloudflareTunnel(PORT)
    try:
        url = await tunnel.start()
        ui.log(f"INFO tunnel url={url}")
        ui.log("INFO waiting for opponent...")
    except RuntimeError as e:
        ui.log(f"WARN {e}")
        ui.log(f"INFO fallback local ws://127.0.0.1:{PORT}")
        url = None

    # 使用 asyncio.to_thread 让 curses 输入在主线程运行
    await run_ui_loop(ui, game, side="r", send_move_callback=None)
    await server.stop()
    if tunnel.process:
        await tunnel.stop()

async def join_game(ui, url):
    game = Game()
    latest_fen = [game.to_fen()]

    def on_sync(fen):
        latest_fen[0] = fen
        game.sync_from_fen(fen)

    client = GameClient(url, on_sync=on_sync)
    client_task = asyncio.create_task(client.connect())

    await run_ui_loop(ui, game, side="b", send_move_callback=client.send_move)
    await client.close()
    client_task.cancel()

async def run_ui_loop(ui, game, side, send_move_callback):
    loop = asyncio.get_event_loop()
    stdscr = ui.stdscr

    def input_thread():
        while True:
            key = stdscr.getch()
            loop.call_soon_threadsafe(ui_input_queue.put_nowait, key)

    ui_input_queue = asyncio.Queue()
    threading.Thread(target=input_thread, daemon=True).start()

    while True:
        ui.draw(game.board, side, game.status)
        try:
            key = await asyncio.wait_for(ui_input_queue.get(), timeout=0.1)
        except asyncio.TimeoutError:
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
        elif key == ord("\n"):
            cr, cc = ui.cursor
            if ui.selected is None:
                piece = game.board.piece_at(cr, cc)
                if piece and game.board._is_own_piece(piece):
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
    stdscr.addstr(2, 2, "输入对方 URL (wss://...): ")
    stdscr.refresh()
    url = stdscr.getstr(3, 2, 80).decode("utf-8")
    curses.noecho()
    return url

async def main():
    mode = curses.wrapper(menu)
    if mode is None:
        return

    if mode == "join":
        url = curses.wrapper(ask_url)
    else:
        url = None

    def run(stdscr):
        ui = UI(stdscr)
        if mode == "host":
            asyncio.run(host_game(ui))
        else:
            asyncio.run(join_game(ui, url))

    curses.wrapper(run)

if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: 提交**

```bash
git add main.py
git commit -m "feat: add main entry point with menu and game loop"
```

---

## Task 12: README 与使用说明

**Files:**
- Create: `README.md`

- [ ] **Step 1: 编写 README**

```markdown
# 终端象棋（上班摸鱼版）

一个零成本、跨网络联机的终端中国象棋。

## 安装

```bash
pip install -r requirements.txt
```

Windows 用户还需要：

```bash
pip install windows-curses
```

安装 Cloudflare Tunnel（用于跨网联机）：

```bash
# macOS
brew install cloudflared

# Linux
# 参见 https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
```

## 使用

### 创建对局（红方）

```bash
python main.py
```

选择 `[1] 创建对局`，程序会输出一个 `wss://...` 的 URL，把 URL 发给朋友。

### 加入对局（黑方）

```bash
python main.py
```

选择 `[2] 加入对局`，粘贴对方发来的 URL。

## 操作

- 方向键移动光标
- 回车选中棋子并走到目标位置
- `q` / ESC 退出

## 注意事项

- 主机下线则对局中断。
- 伪装 debug 信息不会覆盖棋盘。
```

- [ ] **Step 2: 提交**

```bash
git add README.md
git commit -m "docs: add README with usage instructions"
```

---

## Task 13: 集成测试与验证

**Files:**
- 全部

- [ ] **Step 1: 运行单元测试**

Run: `pytest -v`
Expected: all tests pass

- [ ] **Step 2: 本地双端联机测试**

在一个终端启动主机：
```bash
python main.py
# 选择 1
```

在另一个终端启动客户端：
```bash
python main.py
# 选择 2，输入 ws://127.0.0.1:8765
```

Expected: 双方能看到棋盘，红方先走，走子后对方棋盘同步更新。

- [ ] **Step 3: Cloudflare Tunnel 测试**

主机模式下确认输出类似：
```
INFO tunnel url=wss://xxx.trycloudflare.com
```

Expected: 朋友在不同网络下能通过该 URL 加入。

- [ ] **Step 4: 提交**

```bash
git commit -m "test: verify local multiplayer and tunnel integration" --allow-empty
```

---

## Self-Review Checklist

- [x] Spec coverage: 棋盘、规则、对局状态、协议、UI、网络、Cloudflare Tunnel、主程序均有对应任务。
- [x] Placeholder scan: 无 TBD/TODO，每个步骤包含可执行代码或命令。
- [x] Type consistency: `Board.to_fen()`、`Game.to_fen()`、`protocol.sync_message()` 均使用 FEN 字符串；坐标使用 `[row, col]` 或 `(row, col)`，网络层转换清晰。

