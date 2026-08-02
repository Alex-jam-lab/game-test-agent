# -*- coding: utf-8 -*-
"""
预言层（Oracle）：定义测试断言与测试场景。

断言函数输入 GameState，输出 (pass, message)。
场景定义"如何驱动游戏 + 何时断言"。
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from game.snake import GameState, Direction
from agent.decision import DecisionProvider, RuleBasedProvider


# ---------------------------------------------------------------------------
# 断言（Oracle checks）
# ---------------------------------------------------------------------------

def check_score_rule(state: GameState):
    """得分 = 食物数 × 10。"""
    expected = state.foods_eaten * 10
    ok = state.score == expected
    return ok, f"score={state.score} expected={expected} (foods={state.foods_eaten})"


def check_length_rule(state: GameState):
    """蛇长 = 初始长度 3 + 食物数。"""
    expected = 3 + state.foods_eaten
    ok = state.length == expected
    return ok, f"len={state.length} expected={expected} (foods={state.foods_eaten})"


def check_alive(state: GameState):
    """游戏应存活。"""
    return state.alive, f"alive={state.alive} reason={state.game_over_reason}"


def check_game_over(state: GameState):
    """游戏应结束。"""
    return (not state.alive), f"alive={state.alive} reason={state.game_over_reason}"


def check_game_over_reason(state: GameState, reason: str):
    """游戏应因指定原因结束。"""
    ok = (not state.alive) and state.game_over_reason == reason
    return ok, f"alive={state.alive} reason={state.game_over_reason} expected_reason={reason}"


def check_score_increased(state: GameState, initial_score: int):
    """得分应增加。"""
    ok = state.score > initial_score
    return ok, f"score={state.score} > initial={initial_score}"


def check_length_increased(state: GameState, initial_len: int):
    """蛇长应增加。"""
    ok = state.length > initial_len
    return ok, f"len={state.length} > initial={initial_len}"


def check_steps(state: GameState, min_steps: int = 1):
    """步数应 >= 最小值。"""
    ok = state.steps >= min_steps
    return ok, f"steps={state.steps} >= {min_steps}"


def check_visual_consistency(observed_head, state_head):
    """视觉感知与内部状态的头位置一致。"""
    ok = observed_head == state_head
    return ok, f"visual_head={observed_head} state_head={state_head}"


# ---------------------------------------------------------------------------
# 场景基类
# ---------------------------------------------------------------------------

@dataclass
class ScenarioResult:
    """单个场景的执行结果。"""
    name: str
    passed: bool = False
    steps: int = 0
    checks: List[dict] = field(default_factory=list)  # [{name, passed, message}]
    final_state: Optional[dict] = None
    error: Optional[str] = None

    def to_dict(self):
        return {
            "name": self.name,
            "passed": self.passed,
            "steps": self.steps,
            "checks": self.checks,
            "final_state": self.final_state,
            "error": self.error,
        }


class TestScenario:
    """测试场景基类：驱动游戏 + 断言。"""

    name: str = "scenario"
    description: str = ""

    def __init__(self, max_steps: int = 1000):
        self.max_steps = max_steps

    def setup(self, interface) -> None:
        """构造测试前置状态（fixture）。默认无操作，子类可覆盖。"""
        pass

    # 子类需实现：根据当前状态返回下一步方向
    def choose_action(self, state: GameState, observation) -> Optional[Direction]:
        raise NotImplementedError

    # 子类需实现：返回该场景的断言函数列表 [(name, callable)]
    def build_checks(self, initial_state: GameState, final_state: GameState):
        return []

    def should_stop(self, state: GameState) -> bool:
        """是否应提前结束（默认：仅死亡时结束）。子类可覆盖。"""
        return False

    def run(self, interface, perception, decision_provider: Optional[DecisionProvider] = None):
        """执行场景，返回 ScenarioResult。"""
        result = ScenarioResult(name=self.name)
        self.setup(interface)  # 构造前置状态（默认无操作）
        initial_state = interface.get_state()
        interface.capture_screen()  # 预热渲染

        try:
            for step_idx in range(self.max_steps):
                state = interface.get_state()
                if not state.alive or self.should_stop(state):
                    break
                obs = perception.surface_to_grid(interface.capture_screen())
                action = self.choose_action(state, obs)
                if action is None:
                    # 无决策，尝试用决策器
                    if decision_provider is not None:
                        action = decision_provider.decide(obs)
                if action is not None:
                    interface.send_direction(action)
                interface.step()
                result.steps = step_idx + 1
                state = interface.get_state()
                if not state.alive:
                    break

            final_state = interface.get_state()
            result.final_state = final_state.to_dict()

            checks = self.build_checks(initial_state, final_state)
            all_pass = True
            for check_name, check_fn in checks:
                try:
                    ok, msg = check_fn(final_state)
                except Exception as exc:  # pragma: no cover
                    ok, msg = False, f"exception: {exc}"
                result.checks.append({"name": check_name, "passed": ok, "message": msg})
                if not ok:
                    all_pass = False
            result.passed = all_pass
        except Exception as exc:
            result.error = str(exc)
            result.passed = False
        return result


# ---------------------------------------------------------------------------
# 具体场景
# ---------------------------------------------------------------------------

class FeedScenario(TestScenario):
    """场景1：自动寻路吃食物。"""
    name = "feed"
    description = "Agent 自动寻路吃到至少 3 个食物，验证得分与长度规则"

    def __init__(self, target_foods: int = 3, max_steps: int = 2000):
        super().__init__(max_steps=max_steps)
        self.target_foods = target_foods
        self.provider = RuleBasedProvider()

    def choose_action(self, state: GameState, observation) -> Optional[Direction]:
        if state.foods_eaten >= self.target_foods:
            return None  # 达成目标
        return self.provider.decide(observation)

    def should_stop(self, state: GameState) -> bool:
        return state.foods_eaten >= self.target_foods

    def build_checks(self, initial_state, final_state):
        return [
            ("score_rule", check_score_rule),
            ("length_rule", check_length_rule),
            ("foods_eaten_target", lambda s: (
                s.foods_eaten >= self.target_foods,
                f"foods={s.foods_eaten} >= {self.target_foods}")),
            ("alive", check_alive),
        ]


class WallCollisionScenario(TestScenario):
    """场景2：引导蛇撞墙。"""
    name = "wall"
    description = "控制蛇直行撞上边界，验证撞墙结束与 reason=wall"

    def __init__(self, direction: Direction = Direction.RIGHT, max_steps: int = 200):
        super().__init__(max_steps=max_steps)
        self.direction = direction

    def choose_action(self, state: GameState, observation) -> Optional[Direction]:
        # 一直朝指定方向走，直到撞墙
        return self.direction

    def build_checks(self, initial_state, final_state):
        return [
            ("game_over", check_game_over),
            ("game_over_reason_wall", lambda s: check_game_over_reason(s, "wall")),
        ]


class SelfCollisionScenario(TestScenario):
    """场景3：引导蛇自撞（确定性 fixture 方案）。

    在 setup 中构造一个 C 形蛇局：
        . . . . . . . .
        . H . B . . . .     H=蛇头(2,1)  B=蛇身
        . B B B . . . .     蛇身从(3,1)向右到(7,1)，再向下到(7,3)，
        . B . . . . . .     再向左到(3,3)，再向上到(3,2)
        . B . . . . . .
        . . . . . . . .
    蛇头 (2,1) 右侧 (3,1) 是蛇身 → 向右一步即自撞（reason=self）。
    这是标准的测试前置状态构造（fixture），确定性、无随机。
    """

    name = "self"
    description = "构造 C 形蛇局，蛇头向右撞上自身"

    def setup(self, interface) -> None:
        """构造 C 形蛇局：蛇头正对自身身体（右侧一格是蛇身）。"""
        game = interface.game
        game.snake = [
            (2, 1),                    # 头 (2,1)
            (3, 1), (4, 1), (5, 1), (6, 1), (7, 1),  # 上边向右
            (7, 2), (7, 3),            # 右边向下
            (6, 3), (5, 3), (4, 3), (3, 3),  # 下边向左
            (3, 2),                    # 左边向上（紧贴蛇头下方）
        ]
        game.food = (20, 20)  # 食物放远，避免干扰
        game.direction = Direction.RIGHT  # 头朝右，下一步即撞身

    def choose_action(self, state: GameState, observation) -> Optional[Direction]:
        # 一直向右直行，第一步就会撞上自己
        return Direction.RIGHT

    def build_checks(self, initial_state, final_state):
        return [
            ("game_over", check_game_over),
            ("game_over_reason_self", lambda s: check_game_over_reason(s, "self")),
        ]


class SurvivalScenario(TestScenario):
    """场景4：存活回归。"""
    name = "survival"
    description = "Agent 自主运行 N 步保持存活，验证状态一致性"

    def __init__(self, target_steps: int = 300, max_steps: int = 2000):
        super().__init__(max_steps=max_steps)
        self.target_steps = target_steps
        self.provider = RuleBasedProvider()

    def choose_action(self, state: GameState, observation) -> Optional[Direction]:
        if state.steps >= self.target_steps:
            return None
        return self.provider.decide(observation)

    def should_stop(self, state: GameState) -> bool:
        return state.steps >= self.target_steps

    def build_checks(self, initial_state, final_state):
        return [
            ("survived_steps", lambda s: check_steps(s, self.target_steps)),
            ("score_rule", check_score_rule),
            ("length_rule", check_length_rule),
            ("alive", check_alive),
        ]


class RegressionScenario(TestScenario):
    """场景5：固定种子回放回归。"""
    name = "regression"
    description = "固定种子 + 固定动作序列，验证数值逻辑完全一致"

    def __init__(self, seed: int = 42, max_steps: int = 200):
        super().__init__(max_steps=max_steps)
        self.seed = seed
        # 固定动作序列（随机生成但固定种子保证可复现）
        rng = random.Random(seed)
        self.actions = [rng.choice(list(Direction)) for _ in range(120)]

    def choose_action(self, state: GameState, observation) -> Optional[Direction]:
        if state.steps >= len(self.actions):
            return None
        return self.actions[state.steps]

    def build_checks(self, initial_state, final_state):
        return [
            ("score_rule", check_score_rule),
            ("length_rule", check_length_rule),
            ("steps_played", lambda s: check_steps(s, 1)),
        ]


# ---------------------------------------------------------------------------
# 场景注册
# ---------------------------------------------------------------------------

def available_scenarios() -> dict:
    """返回场景名 → 场景类工厂。"""
    return {
        FeedScenario.name: FeedScenario,
        WallCollisionScenario.name: WallCollisionScenario,
        SelfCollisionScenario.name: SelfCollisionScenario,
        SurvivalScenario.name: SurvivalScenario,
        RegressionScenario.name: RegressionScenario,
    }


def create_scenario(name: str, **kwargs) -> TestScenario:
    """按名称创建场景实例。"""
    factories = available_scenarios()
    if name not in factories:
        raise KeyError(f"Unknown scenario: {name}. Available: {list(factories)}")
    return factories[name](**kwargs)
