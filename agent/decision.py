# -*- coding: utf-8 -*-
"""
决策层：根据感知结果决定下一步动作。

- DecisionProvider：抽象基类（定义统一的 decide 接口）
- RuleBasedProvider：BFS 安全寻路（默认实现）
- LLMProvider：预留桩，可接入 LLM API（当前不依赖外部 API）
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from collections import deque
from typing import Optional

from game.snake import Direction
from agent.perception import GridObservation, EMPTY, HEAD, BODY, FOOD


class DecisionProvider(ABC):
    """决策器抽象基类。"""

    @abstractmethod
    def decide(self, observation: GridObservation) -> Optional[Direction]:
        """根据网格观察返回下一步方向；返回 None 表示无法决策。"""
        raise NotImplementedError


class RuleBasedProvider(DecisionProvider):
    """基于 BFS 安全寻路的规则决策器。

    策略：
    1. 若蛇头附近存在直接可达食物的安全路径 → 沿路径移动
    2. 否则执行"安全生存策略"：向仍有安全空间的相邻格移动
    3. 均不可行 → 返回 None（由上层兜底）
    """

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()

    def decide(self, observation: GridObservation) -> Optional[Direction]:
        head = observation.head
        food = observation.food
        if head is None:
            return None

        # 1. 优先向食物 BFS
        path = self._bfs(observation, head, food)
        if path and len(path) > 1:
            nxt = path[1]
            return _dir_to(nxt, head)

        # 2. 生存策略：找安全相邻格
        safe = self._safe_neighbors(observation, head)
        if safe:
            # 优先远离自身/墙的方向，简单打分
            best = max(
                safe,
                key=lambda n: self._score(observation, n),
            )
            return _dir_to(best, head)

        return None

    # -- 内部工具 ---------------------------------------------------------------

    def _neighbors(self, head):
        for d in Direction:
            dx, dy = d.delta()
            yield (head[0] + dx, head[1] + dy)

    def _in_bounds(self, observation: GridObservation, pos) -> bool:
        x, y = pos
        return 0 <= x < observation.width and 0 <= y < observation.height

    def _is_free(self, observation: GridObservation, pos) -> bool:
        """判断某格是否可进入（不含蛇身，蛇头可进但一般不用）。"""
        v = observation.at(*pos)
        return v in (EMPTY, FOOD)

    def _safe_neighbors(self, observation: GridObservation, head):
        """蛇头相邻、在界内、且非蛇身的格子。"""
        out = []
        for nxt in self._neighbors(head):
            if self._in_bounds(observation, nxt) and self._is_free(observation, nxt):
                out.append(nxt)
        return out

    def _score(self, observation: GridObservation, pos) -> float:
        """生存评分：越远离自身、越远离边界越高。"""
        x, y = pos
        # 远离蛇身的中心
        cells = observation.snake_cells
        away = sum((x - cx) ** 2 + (y - cy) ** 2 for cx, cy in cells if (cx, cy) != pos)
        # 边界惩罚
        edge_pen = min(x, y, observation.width - 1 - x, observation.height - 1 - y)
        return away - 5 * edge_pen

    def _bfs(self, observation: GridObservation, start, target) -> list:
        """BFS 寻找 start → target 的最短路径（只走安全格）。"""
        if start == target:
            return [start]
        visited = {start}
        q = deque([(start, [start])])
        while q:
            cur, path = q.popleft()
            for nxt in self._neighbors(cur):
                if not self._in_bounds(observation, nxt):
                    continue
                if nxt in visited:
                    continue
                if not self._is_free(observation, nxt):
                    continue
                if nxt == target:
                    return path + [nxt]
                visited.add(nxt)
                q.append((nxt, path + [nxt]))
        return []


class LLMProvider(DecisionProvider):
    """LLM 决策器预留桩。

    实际接入时，可在此将 GridObservation + GameState 序列化为
    文本/图像 prompt，调用 LLM API 返回方向。

    当前实现提供一个演示性启发式回退，保证不依赖外部服务也能运行。
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key

    def decide(self, observation: GridObservation) -> Optional[Direction]:
        # TODO: 接入 LLM API（如 Claude / OpenAI）
        # prompt = self._build_prompt(observation)
        # reply = self._call_llm(prompt)
        # return parse_direction(reply)
        # 演示回退：退化为规则决策
        return RuleBasedProvider().decide(observation)


def _dir_to(nxt, head) -> Direction:
    """根据相邻格与蛇头位置反推方向。"""
    dx = nxt[0] - head[0]
    dy = nxt[1] - head[1]
    if dx == 1:
        return Direction.RIGHT
    if dx == -1:
        return Direction.LEFT
    if dy == 1:
        return Direction.DOWN
    if dy == -1:
        return Direction.UP
    return Direction.RIGHT
