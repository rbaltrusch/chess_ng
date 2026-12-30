# -*- coding: utf-8 -*-
"""Pawn promotion through legal move generation, play and search."""
import pytest

from chess_ng.algorithm import Minimax, ReversibleMove, evaluate_length
from chess_ng.board import BitBoard, Board
from chess_ng.consts import BLACK, WHITE
from chess_ng.fen import construct_fen_notation, load_fen_notation
from chess_ng.game import ChessPositionError, Game, GameParams
from chess_ng.hashing import compute_hash, get_hash_values
from chess_ng.util import Move, convert_str

CAPTURE = "r6k/1P6/8/8/8/8/8/7K w - - 0 1"
KNIGHT_MATE = "8/1KP5/3k4/5Q2/8/8/8/8 w - - 0 1"


def make_game(fen, board=Board, player=WHITE):
    """Set up a game with only the piece types present in the FEN."""
    teams, _ = load_fen_notation(fen)
    values = get_hash_values([p for team in teams.values() for p in team.pieces])
    return Game(teams, Minimax(evaluate_length, values), board, player)


@pytest.mark.parametrize(
    "fen,side,source,advance,capture",
    [
        (CAPTURE, WHITE, "b7", "b8", "a8"),
        ("7k/8/8/8/8/8/1p6/R6K b - - 0 1", BLACK, "b2", "b1", "a1"),
    ],
)
def test_promotion_moves(fen, side, source, advance, capture):
    """Both quiet moves and captures offer all four pieces."""
    game = make_game(fen, player=side)
    pawn, names = game.list_moves(source)
    assert set(names) == {
        f"{square}={symbol}" for square in (advance, capture) for symbol in "QRBN"
    }
    legal = game.player_team.compute_valid_moves(game.board, game.team.pieces)
    assert {move for piece, move in legal if piece is pawn} == {
        Move(convert_str(square), square == capture, symbol)
        for square in (advance, capture)
        for symbol in "QRBN"
    }
    game.run_player(source, capture + "=n")
    assert pawn.representation == "N" + side
    assert game.team.pieces == [game.team.king]


@pytest.mark.parametrize("symbol", ["Q", "R", "B", "N"])
@pytest.mark.parametrize("board", [Board, BitBoard])
def test_reversible_promotion(board, symbol):
    """A nested move keeps the promotion; unwinding restores the original pawn."""
    game = make_game(CAPTURE, board)
    pawn = game.show_piece("b7")
    enemies = game.team.pieces.copy()
    values = game.minimax.hash_values
    original = compute_hash(game.board, values)
    move = Move(convert_str("a8"), True, symbol)
    with ReversibleMove(game.board, pawn, move, game.team.pieces) as step:
        assert step.captured_piece is enemies[0]
        assert pawn.representation == symbol + WHITE
        promoted = compute_hash(game.board, values)
        assert promoted != original
        follow = next(m for m in pawn.compute_valid_moves(game.board) if m.position[1])
        with ReversibleMove(game.board, pawn, follow, game.team.pieces):
            assert pawn.representation == symbol + WHITE
        assert compute_hash(game.board, values) == promoted
    assert not pawn.promoted
    assert pawn.position == convert_str("b7")
    assert pawn.representation == "o" + WHITE
    assert not pawn.position_history and not game.board.move_history
    assert game.team.pieces == enemies and not enemies[0].captured
    assert compute_hash(game.board, values) == original


@pytest.mark.parametrize("board", [Board, BitBoard])
def test_no_double_step_into_promotion(board):
    """Empty move history in a FEN does not put a pawn back on its home rank."""
    game = make_game("7k/8/1P6/8/8/8/8/7K w - - 0 1", board)
    assert game.list_moves("b6")[1] == ["b7"]


@pytest.mark.parametrize("board", [Board, BitBoard])
def test_invalid_capture_keeps_board_intact(board):
    """A rejected promotion must not remove its potential capture."""
    game = make_game(CAPTURE, board)
    pawn = game.show_piece("b7")
    enemies = game.team.pieces.copy()
    invalid = Move(convert_str("a8"), True, "K")
    with pytest.raises(ValueError, match="promotion"):
        game.board.move_piece_and_capture(invalid, pawn, game.team.pieces)
    assert game.team.pieces == enemies and not enemies[0].captured
    assert pawn.position == convert_str("b7") and not pawn.promoted


@pytest.mark.parametrize("board", [Board, BitBoard])
def test_coordinate_only_promotion(board):
    """Legacy callers can still move a pawn using only the destination."""
    game = make_game(CAPTURE, board)
    pawn = game.show_piece("b7")
    with ReversibleMove(game.board, pawn, convert_str("b8"), game.team.pieces):
        assert pawn.representation == "Q" + WHITE
    assert not pawn.promoted


def test_default_queen_and_fen():
    """Two-square input remains valid and the FEN contains the promoted piece."""
    game = make_game(CAPTURE)
    game.run_player("b7", "b8")
    assert construct_fen_notation(game.board, BLACK).startswith("rQ5k/")


@pytest.mark.parametrize("source,target", [("b7", "a8=K"), ("b7", "b8="), ("h1", "h2=R")])
def test_invalid_promotion(source, target):
    """Reject invalid suffixes before moving or capturing."""
    game = make_game(CAPTURE)
    original = construct_fen_notation(game.board, WHITE)
    with pytest.raises(ChessPositionError):
        game.run_player(source, target)
    assert construct_fen_notation(game.board, WHITE) == original
    assert not game.board.move_history


@pytest.mark.parametrize("board", [Board, BitBoard])
def test_knight_mate(board):
    """Only c8=N gives mate. Search must also play the selected promotion."""
    game = make_game(KNIGHT_MATE, board, player=BLACK)
    pawn = game.get_piece(convert_str("c7"), game.team.pieces)
    _, reply = game.minimax.run(game.board, game.player_team, game.team, 2, False)
    assert reply == (pawn, Move(convert_str("c8"), promotion="N"))
    assert not pawn.promoted
    game.run_team(GameParams(depth=2))
    assert game.winner == WHITE
    assert pawn.representation == "N" + WHITE


def test_avoid_stalemate():
    """b8=Q covers h2 and stalemates, whereas b8=R leaves Kh2."""
    game = make_game("8/1P6/8/8/8/8/8/5K1k w - - 0 1", player=BLACK)
    game.run_team(GameParams(depth=2))
    assert game.board[convert_str("b8")].representation == "R" + WHITE
