# -*- coding: utf-8 -*-
"""
感知层：将游戏画面（截图）还原为网格状态。

原理：按格子中心采样像素颜色，与游戏定义的颜色常量比对，
映射为网格矩阵：0=空 1=蛇头 2=蛇身 3=食物。

同时支持将感知结果与内部 GameState 一致性校验，
用于验证"画面即真相"的可靠性。
"""

from __future__ import annotations

import numpy as np
import pygame

from game.snake import (
    CELL,
    MARGIN,
    COLOR_BG,
    COLOR_SNAKE,
    COLOR_HEAD,
    COLOR_FOOD,
    GRID_W,
    GRID_H,
)

# 网格单元格类型
EMPTY = 0
HEAD = 1
BODY = 2
FOOD = 3

_CELL_TYPES = {EMPTY: "empty", HEAD: "head", BODY: "body", FOOD: "food"}


def _color_match(px, target, tol: int = 30) -> bool:
    """判断像素颜色是否与目标颜色近似。"""
    return all(abs(int(a) - int(b)) <= tol for a, b in zip(px, target))


class GridObservation:
    """感知层产出的网格观察结果。"""

    def __init__(self, grid: np.ndarray, width: int, height: int):
        self.grid = grid          # (height, width) int 数组
        self.width = width
        self.height = height

    def at(self, x: int, y: int) -> int:
        if not (0 <= x < self.width and 0 <= y < self.height):
            return EMPTY
        return int(self.grid[y, x])

    @property
    def head(self):
        for y in range(self.height):
            for x in range(self.width):
                if self.grid[y, x] == HEAD:
                    return (x, y)
        return None

    @property
    def food(self):
        for y in range(self.height):
            for x in range(self.width):
                if self.grid[y, x] == FOOD:
                    return (x, y)
        return None

    @property
    def snake_cells(self):
        cells = []
        for y in range(self.height):
            for x in range(self.width):
                v = self.grid[y, x]
                if v in (HEAD, BODY):
                    cells.append((x, y))
        return cells

    def to_matrix_text(self):
        lines = []
        for y in range(self.height):
            row = "".join(_type_char(int(self.grid[y, x])) for x in range(self.width))
            lines.append(row)
        return "\n".join(lines)

    def __repr__(self):
        return f"GridObservation(head={self.head}, food={self.food}, cells={len(self.snake_cells)})"


def _type_char(v: int) -> str:
    return {EMPTY: ".", HEAD: "H", BODY: "B", FOOD: "F"}[v]


class Perception:
    """感知器：截图像素识别 → 网格状态。"""

    def __init__(self, tol: int = 30):
        self.tol = tol

    def surface_to_grid(self, surface) -> GridObservation:
        """将 pygame Surface 转为网格观察。"""
        raw = pygame_to_array(surface)
        grid = np.zeros((GRID_H, GRID_W), dtype=np.int32)

        for gy in range(GRID_H):
            for gx in range(GRID_W):
                # 采样格子中心像素
                cx = gx * CELL + CELL // 2
                cy = MARGIN + gy * CELL + CELL // 2
                px = raw[cy, cx]
                if _color_match(px, COLOR_HEAD, self.tol):
                    grid[gy, gx] = HEAD
                elif _color_match(px, COLOR_SNAKE, self.tol):
                    grid[gy, gx] = BODY
                elif _color_match(px, COLOR_FOOD, self.tol):
                    grid[gy, gx] = FOOD
                else:
                    grid[gy, gx] = EMPTY

        return GridObservation(grid, GRID_W, GRID_H)

    def surface_to_state(self, surface) -> dict:
        """将画面转为更接近 GameState 的字典（供决策层/预言层使用）。"""
        obs = self.surface_to_grid(surface)
        head = obs.head
        food = obs.food
        cells = obs.snake_cells
        return {
            "head": head,
            "food": food,
            "snake_cells": cells,
            "alive": head is not None,
            "grid_w": GRID_W,
            "grid_h": GRID_H,
        }


def pygame_to_array(surface) -> np.ndarray:
    """将 pygame Surface 转为 numpy 数组 (H, W, 3) RGB。"""
    arr = pygame.surfarray.array3d(surface)
    # surfarray 返回 (W, H, 3)，转置为 (H, W, 3)
    arr = np.transpose(arr, (1, 0, 2))
    return arr
