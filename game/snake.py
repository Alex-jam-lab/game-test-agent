# -*- coding: utf-8 -*-
"""
贪吃蛇示例游戏：作为被测试对象。

包含：
- GameState：可序列化的内部状态数据类（供预言层做精确断言）
- SnakeGame：pygame 渲染 + 游戏逻辑（支持 headless 模式）
- 数值逻辑约定：
    * 得分 = 已吃食物数 × 10
    * 蛇长 = 初始长度(3) + 已吃食物数
    * 每帧蛇移动一格，未进食时尾部收缩一格
    * 撞墙或自撞 → 游戏结束（记录 game_over_reason）
"""

import os
import random
from dataclasses import dataclass, field
from enum import Enum

# 允许在无显示环境（CI）中以 headless 模式运行
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
if os.environ.get("SNAKE_HEADLESS"):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402


# ---------------------------------------------------------------------------
# 常量与枚举
# ---------------------------------------------------------------------------

class GameOverReason(Enum):
    """游戏结束原因。"""
    NONE = "none"
    WALL = "wall"
    SELF = "self"


class Direction(Enum):
    """移动方向。"""
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"

    def delta(self):
        return _DIR_DELTA[self]

    def opposite(self):
        return _DIR_OPPOSITE[self]


_DIR_DELTA = {
    Direction.UP: (0, -1),
    Direction.DOWN: (0, 1),
    Direction.LEFT: (-1, 0),
    Direction.RIGHT: (1, 0),
}

_DIR_OPPOSITE = {
    Direction.UP: Direction.DOWN,
    Direction.DOWN: Direction.UP,
    Direction.LEFT: Direction.RIGHT,
    Direction.RIGHT: Direction.LEFT,
}

KEY_TO_DIRECTION = {
    pygame.K_UP: Direction.UP,
    pygame.K_DOWN: Direction.DOWN,
    pygame.K_LEFT: Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT,
    pygame.K_w: Direction.UP,
    pygame.K_s: Direction.DOWN,
    pygame.K_a: Direction.LEFT,
    pygame.K_d: Direction.RIGHT,
}

# 网格与渲染
GRID_W = 24
GRID_H = 24
CELL = 20
MARGIN = 40  # 顶部信息栏高度
WINDOW_W = GRID_W * CELL
WINDOW_H = GRID_H * CELL + MARGIN

# 颜色约定（感知层依赖这些精确颜色做识别）
COLOR_BG = (10, 10, 10)        # 背景
COLOR_SNAKE = (60, 179, 60)    # 蛇身 森林绿
COLOR_HEAD = (0, 255, 0)       # 蛇头 亮绿
COLOR_FOOD = (220, 20, 60)     # 食物 猩红
COLOR_GRID = (30, 30, 30)      # 网格线
COLOR_TEXT = (200, 200, 200)

INIT_LENGTH = 3
FPS = 8


# ---------------------------------------------------------------------------
# 状态数据类
# ---------------------------------------------------------------------------

@dataclass
class GameState:
    """可序列化、可比较的完整游戏状态。"""
    snake: list = field(default_factory=list)   # 蛇身坐标 [(x, y), ...]，蛇头在下标 0
    head: tuple = (0, 0)
    direction: str = "right"
    food: tuple = (0, 0)
    score: int = 0
    foods_eaten: int = 0
    alive: bool = True
    steps: int = 0
    grid_w: int = GRID_W
    grid_h: int = GRID_H
    game_over_reason: str = GameOverReason.NONE.value
    seed: int = 0

    @property
    def length(self) -> int:
        return len(self.snake)

    def to_dict(self):
        return {
            "snake": [list(p) for p in self.snake],
            "head": list(self.head),
            "direction": self.direction,
            "food": list(self.food),
            "score": self.score,
            "foods_eaten": self.foods_eaten,
            "length": len(self.snake),
            "alive": self.alive,
            "steps": self.steps,
            "grid_w": self.grid_w,
            "grid_h": self.grid_h,
            "game_over_reason": self.game_over_reason,
            "seed": self.seed,
        }


# ---------------------------------------------------------------------------
# 游戏主体
# ---------------------------------------------------------------------------

class SnakeGame:
    """贪吃蛇游戏：逻辑与渲染。

    - 使用 `step()` 推进一帧逻辑，支持在无 pygame 事件的 headless 模式运行
    - 通过 `handle_event()` 处理键盘输入（同进程注入使用）
    - `get_state()` 返回 GameState 供预言层断言
    - `render()` 仅在窗口模式绘制
    """

    def __init__(self, seed: int = 0, headless: bool = False, grid_w: int = GRID_W,
                 grid_h: int = GRID_H, init_length: int = INIT_LENGTH, fps: int = FPS):
        self.grid_w = grid_w
        self.grid_h = grid_h
        self.init_length = init_length
        self.headless = headless
        self.fps = fps
        self.rng = random.Random(seed)
        self.seed = seed

        self.screen = None
        self.clock = None
        if not headless:
            pygame.init()
            self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
            pygame.display.set_caption("Snake Demo - Game Test Agent Target")
            self.clock = pygame.time.Clock()
        else:
            pygame.init()
            self.screen = pygame.Surface((WINDOW_W, WINDOW_H))

        self._reset()

    # -- 状态初始化 ---------------------------------------------------------

    def _reset(self):
        """初始化一局游戏。蛇从中心偏左出发，头朝右。"""
        cx = self.grid_w // 2
        cy = self.grid_h // 2
        self.snake = [(cx - i, cy) for i in range(self.init_length)]
        self.direction = Direction.RIGHT
        self.foods_eaten = 0
        self.score = 0
        self.alive = True
        self.steps = 0
        self.game_over_reason = GameOverReason.NONE
        self._place_food()

    def _place_food(self):
        """在空白位置随机放置食物。"""
        occupied = set(self.snake)
        free = [
            (x, y)
            for y in range(self.grid_h)
            for x in range(self.grid_w)
            if (x, y) not in occupied
        ]
        if not free:
            # 蛇占满全屏 → 视为胜利结束
            self.alive = False
            self.game_over_reason = GameOverReason.SELF  # 复用标记：棋盘已满
            return
        self.food = self.rng.choice(free)

    # -- 逻辑 ------------------------------------------------------------------

    def handle_event(self, event):
        """处理键盘事件，设置新方向（不允许 180° 反向）。"""
        if event.type == pygame.KEYDOWN and self.alive:
            new_dir = KEY_TO_DIRECTION.get(event.key)
            if new_dir is not None and new_dir != self.direction.opposite():
                self.direction = new_dir

    def set_direction(self, direction: Direction):
        """直接设置方向（供 Agent 注入）。"""
        if self.alive and direction != self.direction.opposite():
            self.direction = direction

    def step(self):
        """推进一帧：移动、进食、碰撞判定。"""
        if not self.alive:
            return
        dx, dy = self.direction.delta()
        head_x, head_y = self.snake[0]
        new_head = (head_x + dx, head_y + dy)

        # 撞墙判定
        if not (0 <= new_head[0] < self.grid_w and 0 <= new_head[1] < self.grid_h):
            self.alive = False
            self.game_over_reason = GameOverReason.WALL
            return

        # 自撞判定（注意：尾部即将移走，若新头恰为即将移走的尾格则不算自撞）
        will_eat = new_head == self.food
        body = self.snake[:-1] if not will_eat else self.snake
        if new_head in body:
            self.alive = False
            self.game_over_reason = GameOverReason.SELF
            return

        self.snake.insert(0, new_head)

        if will_eat:
            self.foods_eaten += 1
            self.score = self.foods_eaten * 10  # 数值约定
            self._place_food()
        else:
            self.snake.pop()

        self.steps += 1

    # -- 对外访问 ---------------------------------------------------------------

    def get_state(self) -> GameState:
        return GameState(
            snake=list(self.snake),
            head=self.snake[0],
            direction=self.direction.value,
            food=self.food,
            score=self.score,
            foods_eaten=self.foods_eaten,
            alive=self.alive,
            steps=self.steps,
            grid_w=self.grid_w,
            grid_h=self.grid_h,
            game_over_reason=self.game_over_reason.value,
            seed=self.seed,
        )

    # -- 渲染 ---------------------------------------------------------------------

    def render(self):
        """渲染一帧画面。headless 模式渲染到离屏 Surface。"""
        self.screen.fill(COLOR_BG)
        # 网格线
        for gx in range(self.grid_w + 1):
            pygame.draw.line(self.screen, COLOR_GRID,
                             (gx * CELL, MARGIN), (gx * CELL, MARGIN + self.grid_h * CELL))
        for gy in range(self.grid_h + 1):
            pygame.draw.line(self.screen, COLOR_GRID,
                             (0, MARGIN + gy * CELL), (WINDOW_W, MARGIN + gy * CELL))
        # 蛇身
        for i, (sx, sy) in enumerate(self.snake):
            color = COLOR_HEAD if i == 0 else COLOR_SNAKE
            rect = pygame.Rect(sx * CELL, MARGIN + sy * CELL, CELL, CELL)
            pygame.draw.rect(self.screen, color, rect)
            if i == 0:
                pygame.draw.rect(self.screen, (255, 255, 255), rect, 1)
        # 食物
        if self.alive:
            fx, fy = self.food
            center = (fx * CELL + CELL // 2, MARGIN + fy * CELL + CELL // 2)
            pygame.draw.circle(self.screen, COLOR_FOOD, center, CELL // 2 - 2)
        # 顶部信息
        font = pygame.font.SysFont("consolas", 20)
        text = font.render(
            f"Score:{self.score}  Len:{len(self.snake)}  "
            f"{'GAME OVER(' + self.game_over_reason.value + ')' if not self.alive else 'Alive'}",
            True, COLOR_TEXT)
        self.screen.blit(text, (8, 10))

        if not self.headless:
            pygame.display.flip()

    def tick(self):
        """窗口模式下的帧时钟。"""
        if self.clock is not None:
            self.clock.tick(self.fps)

    # -- 生命周期 ----------------------------------------------------------------

    def close(self):
        """关闭游戏。"""
        try:
            pygame.quit()
        except Exception:
            pass
