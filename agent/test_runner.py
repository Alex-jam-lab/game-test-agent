# -*- coding: utf-8 -*-
"""
测试运行器：按顺序执行所选场景，收集结果并输出报告。

流程：
1. 创建 GameInterface（headless / 真实窗口，inject / real 输入）
2. 创建 Perception 感知器
3. 按场景列表逐一运行（每场景使用独立的一局游戏）
4. 收集 ScenarioResult，交给 reporter 输出 JSON / Markdown / 截图
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional

from core.game_interface import GameInterface
from agent.perception import Perception
from agent.oracle import TestScenario, ScenarioResult


@dataclass
class RunnerConfig:
    """测试运行配置。"""
    scenarios: List[str] = field(default_factory=list)   # 场景名列表，[] = 全部
    seed: int = 0
    headless: bool = True
    action_mode: str = "inject"
    report_dir: str = "report"
    save_screenshots: bool = True
    screenshot_step: int = 20     # 每 N 步截图一张
    fps: int = 8                  # 窗口模式演示帧率（headless 无影响）


class TestRunner:
    """场景执行器。"""

    def __init__(self, config: RunnerConfig):
        self.config = config
        self.interface = GameInterface(
            seed=config.seed,
            headless=config.headless,
            action_mode=config.action_mode,
            fps=config.fps,
        )
        self.perception = Perception()
        self.results: List[ScenarioResult] = []
        os.makedirs(config.report_dir, exist_ok=True)

    def run(self) -> List[ScenarioResult]:
        """运行所有场景，返回结果列表。"""
        self.interface.start()
        try:
            for name in self._scenario_names():
                result = self._run_one(name)
                self.results.append(result)
                self._log_result(result)
            return list(self.results)
        finally:
            self.interface.stop()

    # -- 内部实现 ---------------------------------------------------------------

    def _scenario_names(self) -> List[str]:
        from agent.oracle import available_scenarios
        all_names = list(available_scenarios())
        if not self.config.scenarios:
            return all_names
        invalid = [s for s in self.config.scenarios if s not in all_names]
        if invalid:
            raise ValueError(f"Unknown scenarios: {invalid}. Available: {all_names}")
        return self.config.scenarios

    def _run_one(self, name: str) -> ScenarioResult:
        from agent.oracle import create_scenario
        scenario: TestScenario = create_scenario(name)
        # 每个场景开一局新游戏，保证相互独立
        self.interface.reset(seed=self.config.seed)

        print(f"[runner] 运行场景: {name} ...")
        result = scenario.run(self.interface, self.perception)
        result.name = name

        if self.config.save_screenshots:
            self._save_screenshots(name, result.steps)
        return result

    def _save_screenshots(self, name: str, total_steps: int):
        """保存过程中关键帧截图（每 screenshot_step 步一张 + 首尾帧）。"""
        import pygame
        shot_dir = os.path.join(self.config.report_dir, "screenshots", name)
        os.makedirs(shot_dir, exist_ok=True)

        # 由于场景执行中已结束，重新启动一局并快进保存（简化：保存首尾帧）
        self.interface.reset(seed=self.config.seed)
        pygame.event.clear()
        saved = 0
        for step in range(min(total_steps, 2000)):
            state = self.interface.get_state()
            if not state.alive:
                break
            if step == 0 or (step + 1) % self.config.screenshot_step == 0 or step + 1 == total_steps:
                surface = self.interface.capture_screen()
                pygame.image.save(surface, os.path.join(shot_dir, f"step_{step:04d}.png"))
                saved += 1
            from agent.oracle import create_scenario
            scenario = create_scenario(name)
            obs = self.perception.surface_to_grid(self.interface.capture_screen())
            action = scenario.choose_action(state, obs)
            if action is not None:
                self.interface.send_direction(action)
            self.interface.step()
        print(f"[runner] 场景 {name}: 已保存 {saved} 张截图 → {shot_dir}")

    def _log_result(self, result: ScenarioResult):
        status = "PASS" if result.passed else "FAIL"
        print(f"[runner] 场景 {result.name}: {status} (steps={result.steps}, "
              f"checks={len(result.checks)})")
        for c in result.checks:
            cstatus = "PASS" if c["passed"] else "FAIL"
            print(f"    - [{cstatus}] {c['name']}: {c['message']}")
        if result.error:
            print(f"    - ERROR: {result.error}")
