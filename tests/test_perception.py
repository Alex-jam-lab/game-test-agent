# -*- coding: utf-8 -*-
"""感知层单元测试：截图 → 网格状态识别。"""

import os
os.environ["SNAKE_HEADLESS"] = "1"

from game.snake import SnakeGame
from agent.perception import Perception, EMPTY, HEAD, BODY, FOOD


def test_perception_matches_game_state():
    game = SnakeGame(seed=0, headless=True)
    game.render()
    surface = game.screen.copy()

    perception = Perception()
    obs = perception.surface_to_grid(surface)

    state = game.get_state()
    # 蛇头位置一致
    assert obs.head == state.head
    # 食物位置一致
    assert obs.food == state.food
    # 蛇身格数一致（含头）
    assert len(obs.snake_cells) == state.length


def test_perception_food_detection():
    game = SnakeGame(seed=0, headless=True)
    # 固定食物位置
    game.food = (3, 3)
    game.render()
    surface = game.screen.copy()

    perception = Perception()
    obs = perception.surface_to_grid(surface)
    assert obs.food == (3, 3)
