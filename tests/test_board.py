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


def test_legal_moves_for_chariot():
    b = Board()
    assert b.is_legal_move(9, 0, 8, 0) is True
    assert b.is_legal_move(9, 0, 9, 1) is False


def test_horse_move_blocked():
    # 红马 (9,1) 前方 (8,1) 有车，被别腿
    fen = "rnbakabnr/9/1c5c1/p1p1p1p1p/9/9/9/9/1R7/RNBAKABNR r"
    b = Board.from_fen(fen)
    assert b.is_legal_move(9, 1, 7, 0) is False
    assert b.is_legal_move(9, 1, 7, 2) is False


def test_cannon_capture_requires_screen():
    # 红炮 (7,1) 想吃黑卒 (3,1)，但中间无子（炮吃子必须隔一个子）
    fen = "rnbakabnr/9/1c5c1/1p7/9/9/9/1C5C1/9/RNBAKABNR r"
    b = Board.from_fen(fen)
    assert b.is_legal_move(7, 1, 3, 1) is False


def test_find_king_positions():
    b = Board()
    assert b.king_position("r") == (9, 4)
    assert b.king_position("b") == (0, 4)


def test_is_in_check():
    fen = "4k4/9/9/9/9/9/9/9/9/4R4 r"
    b = Board.from_fen(fen)
    assert b.is_in_check("b") is True


def test_checkmate_simple():
    # 黑将 (0,3)，红车 (0,4)(0,6) 封横向，红车 (2,3) 控中路，黑将无法逃脱
    fen = "3kR1R3/9/3R5/9/9/9/9/9/9/9 b"
    b = Board.from_fen(fen)
    assert b.is_checkmate("b") is True


def test_pawn_moves():
    b = Board()
    # 红兵未过河只能前进一格
    assert b.is_legal_move(6, 0, 5, 0) is True
    assert b.is_legal_move(6, 0, 4, 0) is False
    assert b.is_legal_move(6, 0, 5, 1) is False  # 未过河不能横走

    # 已过河的红兵可以前进或横走，不能后退
    fen = "3k5/9/9/P8/9/9/9/9/9/4K4 r"
    b = Board.from_fen(fen)
    assert b.is_legal_move(3, 0, 2, 0) is True
    assert b.is_legal_move(3, 0, 3, 1) is True
    assert b.is_legal_move(3, 0, 4, 0) is False


def test_chariot_cannot_jump():
    # 简化局面：红车在 (9,0)，(7,0) 有黑卒，(6,0) 黑卒更靠前
    fen = "9/9/9/9/9/9/p8/9/9/R8 r"
    b = Board.from_fen(fen)
    # 可以吃 (6,0) 的卒
    assert b.is_legal_move(9, 0, 6, 0) is True
    # 不能越过卒到 (5,0)
    assert b.is_legal_move(9, 0, 5, 0) is False
    # 可以走到 (7,0) 与 (8,0) 之间的空格 (8,0)
    assert b.is_legal_move(9, 0, 8, 0) is True


def test_king_cannot_leave_palace():
    # 简化局面：只有红帅在九宫中心 9,4
    fen = "9/9/9/9/9/9/9/9/9/4K4 r"
    b = Board.from_fen(fen)
    # 可以在九宫内移动
    assert b.is_legal_move(9, 4, 9, 3) is True
    assert b.is_legal_move(9, 4, 8, 4) is True
    # 不能走出九宫
    assert b.is_legal_move(9, 4, 9, 2) is False
    assert b.is_legal_move(9, 4, 7, 4) is False
    assert b.is_legal_move(9, 4, 9, 5) is True
    assert b.is_legal_move(9, 4, 8, 5) is False  # 士的走法，帅不能斜走


def test_kings_cannot_face():
    # 黑将 0,4，红帅 9,4，中间有车挡着
    fen = "4k4/9/9/9/9/4R4/9/9/9/4K4 r"
    b = Board.from_fen(fen)
    # 移开车导致照面，非法
    assert b.is_legal_move(5, 4, 5, 3) is False
    assert b.is_legal_move(5, 4, 4, 4) is True
