# -*- coding: utf-8 -*-
# type: ignore
"""
Created on Sat Jan  1 13:28:41 2022

@author: richa
"""
import itertools
from unittest.mock import Mock

import pytest

from chess_ng.board import BitBoard, Board
from chess_ng.fen import load_fen_notation
from chess_ng.game import Game, GameParams
from chess_ng.piece import Pawn, Piece, Bishop
from chess_ng.util import convert_str
from chess_ng.algorithm import ReversibleMove

#pylint: disable=missing-function-docstring
@pytest.mark.parametrize("board_type", [Board, BitBoard])
@pytest.mark.parametrize(
    "rank, expected",
    [
        ("8", True),
        ("N7", True),
        ("7b", True),
        ("B1b1B3", True),
        ("Bb6", False),
        ("NN6", False),
        ("N1b5", False),
        ("p7", False),
        ("R7", False),
        ("q7", False),
    ],
)
def test_insufficient_material(board_type, rank, expected):
    teams, _ = load_fen_notation(f"7k/8/8/8/{rank}/8/8/K7 w")
    board = board_type([p for team in teams.values() for p in team.pieces])
    assert board.is_draw() is expected


def test_bare_kings_stop_before_search():
    teams, _ = load_fen_notation("7k/8/8/8/8/8/8/K7 b")
    game = Game(teams, Mock())
    assert game.is_over
    assert game.run_team(GameParams()) is None
    game.minimax.run.assert_not_called()
    assert game.is_draw and game.winner is None
    assert list(game.consume_messages()) == ["Draw by insufficient material."]


def test_player_captures_last_rook():
    teams, _ = load_fen_notation("7k/8/8/8/8/8/r7/K7 w")
    game = Game(teams, Mock())
    game.run_player("a1", "a2")
    assert game.is_draw and game.winner is None


def test_engine_captures_last_rook():
    teams, _ = load_fen_notation("7k/7R/8/8/8/8/8/K7 b")
    game = Game(teams, Mock())
    king = game.team.pieces[0]
    game.minimax.run.return_value = (0, (king, Mock(position=convert_str("h7"))))
    assert game.run_team(GameParams()) is not None
    assert game.is_draw and game.winner is None


def test_board_len():
    piece = Pawn(direction=-1, position="a2", representation="o1")
    piece2 = Pawn(direction=-1, position="b5", representation="o2")
    board = Board(pieces=[piece, piece2], size=8)
    assert len(board._pieces) == 2


def test_board_capture():
    piece = Pawn(direction=-1, position="a2", representation="o1")
    piece2 = Pawn(direction=-1, position="b3", representation="o2")
    board = Board(pieces=[piece, piece2], size=8)

    position = convert_str("b3")
    board.capture_at(position)
    assert len(board._pieces) == 1


@pytest.mark.parametrize(
    "pieces,size",
    [
        ({}, 8),
        ([Piece([], (0, 0), "o1")], 8),
        ([Piece([], pos, "o1") for pos in itertools.product(range(8), repeat=2)], 8),
        ([Piece([], pos, "o1") for pos in itertools.product(range(8), repeat=2)], 4),
    ],
)
def test_board_iter(pieces, size):
    board = Board(pieces, size)
    assert len(list(board)) == size


def test_board_getitem():
    piece = Pawn(direction=-1, position="a2", representation="o1")
    board = Board(pieces=[piece], size=8)
    pos = convert_str("a2")
    assert board[pos] is piece  # exists
    assert board[0, 0] is None  # doesnt exist, square is empty


def test_board_move_piece():
    piece = Pawn(direction=-1, position="a2", representation="o1")
    board = Board(pieces=[piece], size=8)
    assert len(board._pieces) == 1

    pos = convert_str("a3")
    board.move_piece(piece, pos)
    assert len(board._pieces) == 1
    assert board[pos] is piece


def test_board_is_empty_at():
    piece = Pawn(direction=-1, position="a2", representation="o1")
    board = Board(pieces=[piece], size=8)

    pos = convert_str("a2")
    assert not board.is_empty_at(pos)  # contains a2 pawn

    pos = convert_str("a3")
    assert board.is_empty_at(pos)  # empty


def test_board_repr():
    piece = Pawn(direction=-1, position="a2", representation="o1")
    board = Board(pieces=[piece], size=8)
    board.__repr__()

def test_board_fifty_move_draw():
    bishop = Bishop(direction=-1, position="a1", representation="B1")
    board = Board(pieces=[bishop], size=8)
    for _ in range(49):
        board.move_piece(bishop, (1,1))
        board.move_piece(bishop, (0,0))
    board.move_piece(bishop, (1,1))
    with ReversibleMove(board, bishop, position=(0,0), enemy_pieces=[]):
        assert board.is_draw_by_fifty_moves()
    assert not board.is_draw_by_fifty_moves()
