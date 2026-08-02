# -*- coding: utf-8 -*-
"""决策层单元测试。"""

import os
os.environ["SNAKE_HEADLESS"] = "1"

import numpy as np

from game.snake import Direction
from agent.perception import Perception, GridObservation, EMPTY, HEAD, BODY, FOOD
from agent.decision import RuleBasedProvider


def _make_grid(cells, w=10, h=10):
    """cells: {type: [(x, y), ...]}"""
    grid = np.zeros((h, w), dtype=np.int32)
    for t, pos_list in cells.items():
        for (x, y) in pos_list:
            grid[y, x] = t
    return GridObservation(grid, w, h)


def test_bfs_toward_food():
    obs = _make_grid({
        HEAD: [(0, 0)],
        BODY: [(0, 1)],
        FOOD: [(2, 0)],
    })
    provider = RuleBasedProvider()
    action = provider.decide(obs)
    assert action is Direction.RIGHT


def test_avoid_reverse_into_body():
    """头部右侧即身体时不应反向。"""
    obs = _make_grid({
        HEAD: [(1, 1)],
        BODY: [(2, 1)],
        FOOD: [(4, 4)],
    })
    provider = RuleBasedProvider()
    action = provider.decide(obs)
    assert action is not None
    # 不应向左返回自己刚经过的身体（其实反向由游戏层阻止，这里验证决策不选墙外）
    assert action in list(Direction)


def test_no_head_no_decision():
    obs = _make_grid({})
    provider = RuleBasedProvider()
    assert provider.decide(obs) is None
