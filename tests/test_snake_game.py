# -*- coding: utf-8 -*-
"""贪吃蛇游戏逻辑单元测试。"""

import os
os.environ["SNAKE_HEADLESS"] = "1"

import pytest

from game.snake import (
    SnakeGame,
    GameState,
    Direction,
    GameOverReason,
)


def test_initial_state():
    game = SnakeGame(seed=0, headless=True)
    state = game.get_state()
    assert state.alive is True
    assert state.score == 0
    assert state.foods_eaten == 0
    assert state.length == 3
    assert state.direction == "right"
    assert state.steps == 0


def test_step_moves_head():
    game = SnakeGame(seed=0, headless=True)
    before = game.get_state()
    game.step()
    after = game.get_state()
    # 初始朝右，头部 x +1
    assert after.head == (before.head[0] + 1, before.head[1])
    assert after.length == before.length  # 未进食长度不变


def test_eat_food_score_rule():
    """吃食物后：score = foods*10，length = 3 + foods。"""
    game = SnakeGame(seed=0, headless=True)
    # 强制放置食物在蛇头正前方
    head = game.snake[0]
    food_pos = (head[0] + 1, head[1])
    game.food = food_pos
    game.step()
    state = game.get_state()
    assert state.foods_eaten == 1
    assert state.score == 10
    assert state.length == 4


def test_wall_collision():
    game = SnakeGame(seed=0, headless=True)
    # 蛇头在右边界，强制向右
    game.snake[0] = (game.grid_w - 1, 5)
    game.direction = Direction.RIGHT
    game.step()
    state = game.get_state()
    assert state.alive is False
    assert state.game_over_reason == GameOverReason.WALL.value


def test_self_collision():
    game = SnakeGame(seed=0, headless=True)
    # 构造一个 4 格蛇，制造自撞
    game.snake = [(5, 5), (5, 4), (4, 4), (4, 5)]
    game.food = (10, 10)
    # 头 (5,5)，向上走到 (5,4) 撞身体
    game.direction = Direction.UP
    game.step()
    state = game.get_state()
    assert state.alive is False
    assert state.game_over_reason == GameOverReason.SELF.value


def test_no_180_degree_reversal():
    game = SnakeGame(seed=0, headless=True)
    game.direction = Direction.RIGHT
    game.set_direction(Direction.LEFT)  # 反向应被拒绝
    assert game.direction is Direction.RIGHT
    game.set_direction(Direction.DOWN)
    assert game.direction is Direction.DOWN


def test_state_serialization():
    game = SnakeGame(seed=0, headless=True)
    d = game.get_state().to_dict()
    assert d["score"] == 0
    assert d["alive"] is True
    assert len(d["snake"]) == 3
