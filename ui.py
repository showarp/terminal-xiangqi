import curses
from debug import DebugFeed


PIECE_NAMES = {
    "R": "車", "N": "馬", "B": "相", "A": "仕", "K": "帥",
    "C": "砲", "P": "兵",
    "r": "車", "n": "馬", "b": "象", "a": "士", "k": "將",
    "c": "炮", "p": "卒",
}

BOARD_WIDTH_CELLS = 9
BOARD_HEIGHT_CELLS = 10
CELL_W = 4
CELL_H = 2
BOARD_W = BOARD_WIDTH_CELLS * CELL_W - 1   # 35
BOARD_H = BOARD_HEIGHT_CELLS * CELL_H - 1  # 19


class UI:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.feed = DebugFeed()
        self.fake_logs = []      # 伪装背景日志
        self.real_logs = []      # 真实程序事件
        self.cursor = (9, 4)
        self.selected = None
        self.valid_targets = []
        curses.curs_set(0)
        self._init_colors()

    def _init_colors(self):
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_WHITE, -1)       # 普通日志
        curses.init_pair(2, 244, -1)                      # 淡灰日志
        curses.init_pair(3, curses.COLOR_YELLOW, -1)      # 红方棋子
        curses.init_pair(4, curses.COLOR_WHITE, -1)       # 黑方棋子
        curses.init_pair(5, curses.COLOR_CYAN, -1)        # 光标/选中
        curses.init_pair(6, curses.COLOR_GREEN, -1)       # 可落子点

    def log(self, message: str):
        self.real_logs.append(message)
        if len(self.real_logs) > 100:
            self.real_logs.pop(0)

    def draw(self, board, turn, side, status=""):
        self.stdscr.clear()
        height, width = self.stdscr.getmaxyx()
        if height < 24 or width < 80:
            self.stdscr.addstr(0, 0, "终端太小，请调整到至少 24x80")
            self.stdscr.refresh()
            return

        board_x = max(2, (width - BOARD_W) // 2 - 4)
        board_y = max(2, (height - BOARD_H) // 2)

        self._ensure_fake_logs(height, width)
        self._draw_background(height, width, board_x, board_y)
        self._draw_board(board, board_y, board_x)
        self._draw_header(width, board_x, turn, side, status)
        self._draw_footer(width, height)
        self.stdscr.refresh()

    def _ensure_fake_logs(self, height, width):
        needed = height * 3 + 20
        while len(self.fake_logs) < needed:
            self.fake_logs.append(self.feed.next(width))

    def _draw_background(self, height, width, board_x, board_y):
        log_attr = curses.color_pair(2)
        board_left = board_x - 1
        board_right = board_x + BOARD_W + 1
        board_top = board_y - 1
        board_bottom = board_y + BOARD_H

        idx = 0
        for row in range(height):
            if row < board_top or row >= board_bottom:
                line = self.fake_logs[idx][:width]
                idx += 1
                self._safe_addstr(row, 0, line, log_attr)
            else:
                # 左侧日志
                if board_left > 0:
                    line = self.fake_logs[idx][:board_left]
                    idx += 1
                    self._safe_addstr(row, 0, line, log_attr)
                # 右侧日志
                if board_right < width:
                    line = self.fake_logs[idx][:width - board_right]
                    idx += 1
                    self._safe_addstr(row, board_right, line, log_attr)

    def _draw_board(self, board, top, left):
        bg_attr = curses.color_pair(2)
        for r in range(board.ROWS):
            row_y = top + r * 2
            for c in range(board.COLS):
                col_x = left + c * 4
                piece = board.piece_at(r, c)
                is_cursor = (r, c) == self.cursor
                is_selected = self.selected == (r, c)
                is_target = (r, c) in self.valid_targets

                if is_cursor or is_selected:
                    attr = curses.color_pair(5) | curses.A_BOLD | curses.A_REVERSE
                elif is_target:
                    attr = curses.color_pair(6) | curses.A_BOLD
                elif piece:
                    attr = curses.color_pair(3) if piece.isupper() else curses.color_pair(4)
                else:
                    attr = bg_attr

                ch = PIECE_NAMES.get(piece, " ") if piece else " "
                if is_target and piece is None:
                    ch = "."

                self._safe_addstr(row_y, col_x, ch, attr)

                if c < board.COLS - 1:
                    self._safe_addstr(row_y, col_x + 2, "-", bg_attr)
                if r < board.ROWS - 1:
                    self._safe_addstr(row_y + 1, col_x, "|", bg_attr)

    def _draw_header(self, width, board_x, turn, side, status):
        # 顶部一行伪装成服务启动日志，包含状态
        header = (
            f"{self.feed.now_short()} [game] INFO "
            f"side={side} turn={turn} status={status} peer=connected"
        )
        self._safe_addstr(0, 0, header[:width], curses.color_pair(1))

    def _draw_footer(self, width, height):
        # 底部 3 行显示最近真实日志
        for i, msg in enumerate(self.real_logs[-3:]):
            line = f"{self.feed.now_short()} [game] INFO {msg}"[:width]
            self._safe_addstr(height - 3 + i, 0, line, curses.color_pair(1))

    def _safe_addstr(self, y, x, text, attr=None):
        try:
            if attr is None:
                self.stdscr.addstr(y, x, text)
            else:
                self.stdscr.addstr(y, x, text, attr)
        except curses.error:
            pass

    def move_cursor(self, dr, dc, board):
        nr = max(0, min(board.ROWS - 1, self.cursor[0] + dr))
        nc = max(0, min(board.COLS - 1, self.cursor[1] + dc))
        self.cursor = (nr, nc)

    def set_valid_targets(self, targets):
        self.valid_targets = targets

    def clear_selection(self):
        self.selected = None
        self.valid_targets = []

    def popup(self, message: str, wait_key=True):
        height, width = self.stdscr.getmaxyx()
        y = height // 2
        x = max(0, (width - len(message)) // 2)
        # 用一行日志样式覆盖
        line = " " * width
        self._safe_addstr(y, 0, line, curses.A_REVERSE)
        self._safe_addstr(y, x, message, curses.A_BOLD | curses.A_REVERSE)
        self.stdscr.refresh()
        if wait_key:
            self.stdscr.getch()
