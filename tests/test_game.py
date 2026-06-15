from game import Game


def test_game_initial_turn():
    g = Game()
    assert g.turn == "r"
    assert g.status == "playing"


def test_game_make_move():
    g = Game()
    assert g.make_move(9, 0, 8, 0) is True
    assert g.turn == "b"


def test_game_invalid_move():
    g = Game()
    assert g.make_move(9, 0, 9, 1) is False
    assert g.turn == "r"
