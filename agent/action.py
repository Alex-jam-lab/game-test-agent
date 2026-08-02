# -*- coding: utf-8 -*-
"""
动作层：将决策结果转换为对游戏的实际输入。

- Action：方向动作枚举（复用 Direction，但命名强调动作语义）
- ActionExecutor：根据运行模式执行动作（inject / real）
"""

from __future__ import annotations

import time
from typing import Optional

import pygame

from game.snake import Direction
from core.game_interface import GameInterface


# 动作 = 方向，语义上强调这是"决策后的动作"
Action = Direction


class ActionExecutor:
    """动作执行器：统一入口，隔离具体输入方式。"""

    def __init__(self, interface: GameInterface, mode: str = "inject"):
        self.interface = interface
        self.mode = mode

    def execute(self, action: Optional[Action]) -> None:
        """执行一个动作（可能为 None，表示不输入，仅推进一帧）。"""
        if action is None:
            return
        self.interface.send_direction(action)

    def step(self, action: Optional[Action] = None) -> None:
        """执行动作并推进一帧。"""
        self.execute(action)
        self.interface.step()


def direction_from_key(key) -> Optional[Action]:
    """从 pygame 按键码映射到方向（供测试/回放使用）。"""
    from game.snake import KEY_TO_DIRECTION
    return KEY_TO_DIRECTION.get(key)
