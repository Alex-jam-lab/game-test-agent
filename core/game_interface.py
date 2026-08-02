# -*- coding: utf-8 -*-
"""
游戏接口层：将 Agent 与具体游戏实现隔离。

提供两种运行模式：
- inject（默认）：同进程直接实例化 SnakeGame，通过 set_direction 注入按键，
  稳定、可复现、适合 CI。
- real（演示）：真实 pygame 窗口，通过 pyautogui 模拟物理键盘输入，
  用于演示"像人类一样操作游戏"。

双通道观测：
- get_state()：读取内部 GameState（高置信度断言）
- capture_screen()：截取画面（视觉感知）
"""

from __future__ import annotations

import os
import time
from typing import Optional

from game.snake import SnakeGame, Direction, KEY_TO_DIRECTION, GameState
import pygame  # noqa: E402


class GameInterface:
    """对游戏的统一访问接口。"""

    def __init__(self, seed: int = 0, headless: bool = False, action_mode: str = "inject",
                 fps: int = 8):
        self.seed = seed
        self.headless = headless
        self.action_mode = action_mode
        self.fps = fps
        if action_mode not in ("inject", "real"):
            raise ValueError(f"Unknown action_mode: {action_mode}")

        self.game: Optional[SnakeGame] = None
        self._started = False

    # -- 生命周期 ----------------------------------------------------------------

    def start(self):
        """启动游戏。"""
        if self._started:
            return
        self.game = SnakeGame(seed=self.seed, headless=self.headless, fps=self.fps)
        self._started = True

    def stop(self):
        """关闭游戏。"""
        if self.game is not None:
            self.game.close()
        self.game = None
        self._started = False

    def reset(self, seed: Optional[int] = None):
        """重置游戏（新开一局）。"""
        if seed is not None:
            self.seed = seed
        self.game = SnakeGame(seed=self.seed, headless=self.headless, fps=self.fps)
        self._started = True

    # -- 观测通道 ------------------------------------------------------------------

    def get_state(self) -> GameState:
        """读取内部状态（预言层精确断言通道）。"""
        if self.game is None:
            raise RuntimeError("Game not started")
        return self.game.get_state()

    def capture_screen(self):
        """截取当前画面，返回 pygame Surface（感知层视觉通道）。"""
        if self.game is None:
            raise RuntimeError("Game not started")
        self.game.render()
        return self.game.screen.copy()

    # -- 动作通道 ----------------------------------------------------------------------

    def send_direction(self, direction: Direction):
        """向游戏发送方向指令（两种模式）。"""
        if self.game is None:
            raise RuntimeError("Game not started")

        if self.action_mode == "inject":
            self._inject_direction(direction)
        else:  # real
            self._real_keypress(direction)

    def _inject_direction(self, direction: Direction):
        """同进程注入：直接设置方向 + 投递 pygame 事件。"""
        self.game.set_direction(direction)
        # 同时投递一个真实按键事件，保持与真实输入路径一致
        key = next((k for k, v in KEY_TO_DIRECTION.items() if v is direction), None)
        if key is not None:
            ev = pygame.event.Event(pygame.KEYDOWN, key=key)
            pygame.event.post(ev)

    def _real_keypress(self, direction: Direction):
        """真实键盘：使用 pyautogui 模拟方向键。"""
        try:
            import pyautogui
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "real 模式需要 pyautogui，请先安装：pip install pyautogui"
            ) from exc
        key_map = {
            Direction.UP: "up",
            Direction.DOWN: "down",
            Direction.LEFT: "left",
            Direction.RIGHT: "right",
        }
        pyautogui.press(key_map[direction])
        time.sleep(0.02)

    # -- 帧驱动 -------------------------------------------------------------------------

    def step(self):
        """推进一帧逻辑。"""
        if self.game is None:
            raise RuntimeError("Game not started")
        self.game.step()
        if not self.headless:
            self.game.tick()
            # 处理窗口事件（保持窗口响应）
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.stop()
                    return
                self.game.handle_event(ev)

    def process_frame(self, direction: Optional[Direction] = None):
        """一步完整闭环：可选设置方向 → 推进一帧。"""
        if direction is not None:
            self.send_direction(direction)
        self.step()
