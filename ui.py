import curses
from debug import DebugFeed
from board import Board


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
        self.side = None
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
        curses.init_pair(7, curses.COLOR_MAGENTA, -1)     # 系统提示

    def log(self, message: str):
        self.real_logs.append(message)
        if len(self.real_logs) > 100:
            self.real_logs.pop(0)

    def _screen_to_board(self, sr, sc):
        if self.side == "b":
            return (Board.ROWS - 1 - sr, Board.COLS - 1 - sc)
        return (sr, sc)

    def _board_to_screen(self, br, bc):
        if self.side == "b":
            return (Board.ROWS - 1 - br, Board.COLS - 1 - bc)
        return (br, bc)

    def draw(self, board, turn, side, status="", undo_counts=None):
        self.side = side
        self.stdscr.clear()
        height, width = self.stdscr.getmaxyx()
        if height < 26 or width < 80:
            self.stdscr.addstr(0, 0, "终端太小，请调整到至少 26x80")
            self.stdscr.refresh()
            return

        board_x = (width - BOARD_W) // 2
        board_y = (height - BOARD_H) // 2

        self._ensure_fake_logs(height, width)
        self._draw_background(height, width, board_x, board_y)
        self._draw_board(board, board_y, board_x)
        self._draw_header(width, turn, side, status, undo_counts)
        self._draw_footer(width, height)
        self.stdscr.refresh()

    def _ensure_fake_logs(self, height, width):
        needed = height * 3 + 20
        while len(self.fake_logs) < needed:
            self.fake_logs.append(self.feed.next(width))

    def _draw_background(self, height, width, board_x, board_y):
        log_attr = curses.color_pair(2)

        idx = 0
        for row in range(height):
            line = self.fake_logs[idx][:width]
            idx += 1
            self._safe_addstr(row, 0, line, log_attr)

    def _draw_board(self, board, top, left):
        bg_attr = curses.color_pair(2)
        rows = range(board.ROWS) if self.side != "b" else range(board.ROWS - 1, -1, -1)
        cols = range(board.COLS) if self.side != "b" else range(board.COLS - 1, -1, -1)

        # 先清空整个棋盘区域背景
        for screen_r, br in enumerate(rows):
            row_y = top + screen_r * 2
            for screen_c, bc in enumerate(cols):
                col_x = left + screen_c * 4
                self._safe_addstr(row_y, col_x, " ", bg_attr)
                if screen_c < board.COLS - 1:
                    self._safe_addstr(row_y, col_x + 1, " ", bg_attr)
                    self._safe_addstr(row_y, col_x + 2, " ", bg_attr)
                if screen_r < board.ROWS - 1:
                    self._safe_addstr(row_y + 1, col_x, " ", bg_attr)
                    if screen_c < board.COLS - 1:
                        self._safe_addstr(row_y + 1, col_x + 1, " ", bg_attr)
                        self._safe_addstr(row_y + 1, col_x + 2, " ", bg_attr)

        # 再画棋盘线和棋子
        for screen_r, br in enumerate(rows):
            row_y = top + screen_r * 2
            for screen_c, bc in enumerate(cols):
                col_x = left + screen_c * 4
                piece = board.piece_at(br, bc)
                is_cursor = (screen_r, screen_c) == self.cursor
                is_selected = self.selected == (screen_r, screen_c)
                is_target = (screen_r, screen_c) in self.valid_targets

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

                if screen_c < board.COLS - 1:
                    self._safe_addstr(row_y, col_x + 2, "-", bg_attr)
                if screen_r < board.ROWS - 1:
                    self._safe_addstr(row_y + 1, col_x, "|", bg_attr)

    def _draw_header(self, width, turn, side, status, undo_counts):
        # 第一行：状态
        undo_str = ""
        if undo_counts:
            undo_str = f" undo=r:{undo_counts.get('r', 0)},b:{undo_counts.get('b', 0)}"
        status_line = (
            f"{self.feed.now_short()} [game] INFO "
            f"side={side} turn={turn} status={status}{undo_str}"
        )
        self._safe_addstr(0, 0, status_line[:width], curses.color_pair(1))
        # 第二行：快捷键提示
        hint = "方向键/回车:走子 | R:就绪 | C:聊天 | U:悔棋 | Q:退出"
        self._safe_addstr(1, 0, hint[:width], curses.color_pair(1) | curses.A_BOLD)

    def _draw_footer(self, width, height):
        # 底部 5 行显示最近真实日志
        log_lines = 5
        for i, msg in enumerate(self.real_logs[-log_lines:]):
            line = f"{self.feed.now_short()} [game] INFO {msg}"[:width]
            attr = curses.color_pair(1)
            if msg.startswith("INFO") and ("started" in msg or "ready" in msg):
                attr = curses.color_pair(7) | curses.A_BOLD
            self._safe_addstr(height - log_lines + i, 0, line, attr)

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
        # targets 是 screen 坐标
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

    def prompt(self, message: str, max_len: int = 80) -> str:
        """弹出输入框，返回用户输入的字符串"""
        height, width = self.stdscr.getmaxyx()
        y = height // 2
        x = 2
        curses.echo()
        # 清空一行
        self._safe_addstr(y, 0, " " * width, curses.A_REVERSE)
        self._safe_addstr(y, x, message, curses.A_BOLD | curses.A_REVERSE)
        self.stdscr.refresh()
        try:
            raw = self.stdscr.getstr(y, x + len(message.encode("gbk", errors="ignore")), max_len)
            return raw.decode("utf-8", errors="ignore").strip()
        except Exception:
            return ""
        finally:
            curses.noecho()
