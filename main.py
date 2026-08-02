# -*- coding: utf-8 -*-
"""
游戏测试 Agent - CLI 入口。

用法示例：
    python main.py                            # 运行全部场景（headless）
    python main.py --scenario feed,wall       # 运行指定场景
    python main.py --headless                 # 无窗口模式（CI 友好）
    python main.py --action-mode real         # 真实键盘模式（需显示窗口）
    python main.py --seed 42                  # 固定随机种子
    python main.py --no-screenshots           # 不保存过程截图
    python main.py --report-dir out           # 自定义报告目录
"""

from __future__ import annotations

import argparse
import sys


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="自动玩游戏并进行功能测试的游戏测试 Agent（贪吃蛇示例）")
    p.add_argument(
        "--scenario", type=str, default="",
        help="要运行的场景，逗号分隔；留空表示全部。可用: feed,wall,self,survival,regression")
    p.add_argument("--seed", type=int, default=0, help="随机种子（默认 0）")
    p.add_argument(
        "--headless", action="store_true",
        help="无窗口模式（默认开启，适合 CI）。使用 --window 可显示窗口")
    p.add_argument("--window", action="store_true", help="显示 pygame 窗口")
    p.add_argument(
        "--action-mode", choices=("inject", "real"), default="inject",
        help="输入方式：inject=同进程事件注入（稳定）；real=pyautogui 真实键盘")
    p.add_argument("--report-dir", type=str, default="report", help="报告输出目录")
    p.add_argument("--no-screenshots", action="store_true", help="不保存过程截图")
    p.add_argument("--screenshot-step", type=int, default=20, help="截图间隔步数")
    p.add_argument(
        "--fps", type=int, default=8,
        help="窗口模式演示帧率（默认 8，调大更快、调小更慢）")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    # headless 默认开启；显式 --window 时关闭
    headless = not args.window

    # 解析场景
    scenarios = [s.strip() for s in args.scenario.split(",") if s.strip()]

    # 需要提前导入以便捕获缺依赖错误
    try:
        from agent.test_runner import TestRunner, RunnerConfig
        from report.reporter import Reporter
    except ImportError as exc:
        print(f"[error] 依赖缺失: {exc}")
        print("请先安装依赖: pip install -r requirements.txt")
        return 1

    config = RunnerConfig(
        scenarios=scenarios,
        seed=args.seed,
        headless=headless,
        action_mode=args.action_mode,
        report_dir=args.report_dir,
        save_screenshots=not args.no_screenshots,
        screenshot_step=args.screenshot_step,
        fps=args.fps,
    )

    print("=" * 60)
    print(f"游戏测试 Agent 启动")
    print(f"  场景: {scenarios or '全部'}")
    print(f"  种子: {args.seed} | 窗口: {'关' if headless else '开'} | 输入: {args.action_mode}")
    if not headless:
        print(f"  帧率: {args.fps} fps（--fps 调大更快，调小更慢）")
    print("=" * 60)

    runner = TestRunner(config)
    try:
        results = runner.run()
    except Exception as exc:
        print(f"[error] 运行失败: {exc}")
        return 1

    reporter = Reporter(report_dir=args.report_dir)
    paths = reporter.generate(
        results,
        metadata={
            "seed": args.seed,
            "headless": headless,
            "action_mode": args.action_mode,
        },
    )

    passed = sum(1 for r in results if r.passed)
    total = len(results)
    print()
    print("=" * 60)
    print(f"测试完成: {passed}/{total} 通过")
    print(f"JSON 报告: {paths['json']}")
    print(f"Markdown 报告: {paths['markdown']}")
    print("=" * 60)

    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
