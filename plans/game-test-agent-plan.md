# 游戏测试 Agent 架构计划

## 1. 目标

构建一个 Python 实现的"自动玩游戏并进行功能测试"的 Agent 系统：

- 提供一个 **2D 贪吃蛇示例游戏**（pygame 实现），作为被测试对象
- Agent 具备 **视觉感知 → 决策 → 模拟输入 → 断言验证 → 报告输出** 的完整闭环
- 演示典型的游戏功能测试场景：正常进食、撞墙、自撞、存活回归、数值逻辑校验

## 2. 总体架构

```mermaid
flowchart LR
    subgraph 被测试对象
        Game[2D贪吃蛇游戏]
        State[GameState 内部状态]
    end
    subgraph Agent 测试闭环
        P[感知层 Perception]
        D[决策层 Decision]
        A[动作层 Action]
        O[预言层 Oracle]
    end
    subgraph 产物
        R[测试报告 JSON/Markdown]
        Shot[过程截图]
    end

    Game -->|截图 双通道| P
    State -->|内部状态查询| P
    P --> D
    D --> A
    A -->|键盘事件注入 或 真实按键| Game
    A --> Game
    O --> R
    P --> O
    O --> Shot
```

Agent 使用**双通道观测**：
1. **视觉通道**：对游戏画面截图做颜色/像素识别，还原为网格状态
2. **状态通道**：直接读取游戏内存中的 `GameState`（用于高置信度断言）

两者互为校验：视觉识别用于"像人类一样理解画面"，状态通道用于"精确断言数值逻辑"。

## 3. 目录结构

```
game-test-agent/
├── game/
│   ├── __init__.py
│   └── snake.py              # 贪吃蛇游戏：渲染、逻辑、GameState、headless 模式
├── core/
│   ├── __init__.py
│   └── game_interface.py     # GameInterface：启动/停止/截图/按键注入/取状态
├── agent/
│   ├── __init__.py
│   ├── perception.py         # 截图 → 网格状态（颜色识别）
│   ├── decision.py           # DecisionProvider 抽象 + 规则寻路实现 + LLM 预留
│   ├── action.py             # Action 枚举与执行（事件注入 / 真实键盘）
│   ├── oracle.py             # 断言函数 + 测试场景定义
│   └── test_runner.py        # 场景执行、结果收集
├── report/
│   ├── __init__.py
│   └── reporter.py           # JSON / Markdown 报告生成
├── tests/                    # Agent 自身的单元测试（pytest）
├── main.py                   # CLI 入口
├── requirements.txt
└── README.md
```

## 4. 模块设计

### 4.1 示例游戏 `game/snake.py`

- 网格 24×24，单格 20px，窗口 480×480；pygame 实现
- 颜色约定：背景黑色、蛇身绿色、蛇头亮绿、食物红色（供感知层识别）
- 数据类 `GameState`：`snake_positions`、`head`、`direction`、`food`、`score`、`alive`、`grid_w/h`
- 核心方法：
  - `step(direction)`：推进一帧逻辑（移动、进食、碰撞判定）
  - `get_state()`：返回当前 `GameState`
  - `handle_event(event)`：响应键盘 KEYDOWN
  - 支持 `headless` 模式（`SDL_VIDEODRIVER=dummy`）用于无窗口 CI 运行
- **数值逻辑约定**（预言层断言依据）：
  - 得分 = 已吃食物数 × 10
  - 蛇长 = 初始长度 3 + 已吃食物数
  - 每帧蛇移动一格，未进食时尾部收缩一格

### 4.2 游戏接口层 `core/game_interface.py`

`GameInterface` 抽象封装对游戏的访问，隔离实现细节：

- `start()` / `stop()`：启动/关闭游戏（支持子进程运行或同进程直接实例化）
- `step()`：驱动游戏推进一帧
- `get_state()`：读取 `GameState`
- `capture_screen()`：截取画面（pygame Surface / numpy 数组）
- `send_key(direction)`：注入方向键
- 双运行模式：
  - **同进程注入模式**（默认，稳定，CI 友好）：直接调用游戏对象 + `pygame.event.post` 注入按键
  - **真实窗口模式**（可选演示）：真实 pygame 窗口 + pyautogui 模拟按键

### 4.3 感知层 `agent/perception.py`

- `capture_grid(surface)`：按格子尺寸采样中心像素颜色，映射为网格状态
  `（空 / 蛇头 / 蛇身 / 食物）`，返回 24×24 矩阵
- 视觉状态与 `GameState` 相互转换，支持一致性校验

### 4.4 决策层 `agent/decision.py`

- `DecisionProvider` 抽象基类：`decide(observation) -> Action`
- `RuleBasedProvider`（默认实现）：
  - 基于视觉网格执行 **BFS/安全寻路**，蛇头朝食物移动
  - 无可行路径时执行"安全环绕/等待"策略避免撞墙、自撞
  - 支持参数：搜索空间、危险判定（相邻身体/边界）
- `LLMProvider`（预留桩）：接口已定义，文档注明可接入 Claude API
  （输入截图 + 状态 JSON，输出下一步方向），当前不依赖任何 API

### 4.5 动作层 `agent/action.py`

- `Action` 枚举：`UP / DOWN / LEFT / RIGHT`
- 执行方式两种，可通过 CLI 切换：
  - `inject`：`pygame.event.post` 注入（稳定）
  - `real`：pyautogui 真实按键（演示真实输入）

### 4.6 预言层 `agent/oracle.py`

断言函数（输入 `GameState` 或观测数据）：

- `assert_score_rule`：得分 = 食物数 × 10
- `assert_length_rule`：蛇长 = 3 + 食物数
- `assert_movement_consistency`：每步蛇身位移/收缩符合规则
- `assert_game_over_by_wall` / `assert_game_over_by_self`
- `assert_survival(steps)`：N 步内不死

测试场景（`TestScenario` 基类 + 具体实现）：

| 场景 | 目标 | 关键断言 |
|------|------|----------|
| `scenario_feed` | 自动寻路吃到食物 | 得分增加、蛇长增加 |
| `scenario_wall` | 引导蛇撞墙 | 游戏结束且原因 = 撞墙 |
| `scenario_self` | 引导蛇自撞 | 游戏结束且原因 = 自撞 |
| `scenario_survival` | 运行 N 步 | 全程存活且状态一致 |
| `scenario_regression` | 固定种子回放 | 数值逻辑与预期完全一致 |

### 4.7 测试运行器与报告 `agent/test_runner.py` + `report/reporter.py`

- 运行器：顺序执行所选场景，逐步记录（步骤序号、观测、决策、动作、状态快照）
- 每场景可选保存过程截图（PNG，存 `report/screenshots/`）
- 报告生成：
  - `report/report.json`：结构化结果（场景、断言、通过/失败、步骤明细）
  - `report/report.md`：人类可读 Markdown 报告

## 5. CLI 入口 `main.py`

```bash
python main.py --scenario all          # 运行全部场景
python main.py --scenario feed,wall    # 选择场景
python main.py --headless              # 无窗口模式（CI）
python main.py --action-mode real      # 真实键盘模式（需窗口）
python main.py --report md,json        # 报告格式
python main.py --seed 42               # 固定随机种子（回归）
```

## 6. 技术选型与依赖

- Python 3.10+
- `pygame>=2.5`：游戏渲染、截图、事件注入
- `numpy>=1.24`：画面像素处理
- `pyautogui`（可选）：真实键盘输入模式
- `pytest`：Agent 自身单元测试

## 7. 实施步骤（对应 Todo）

1. 搭建项目结构与依赖配置
2. 实现贪吃蛇示例游戏（含 GameState 与 headless 模式）
3. 实现游戏接口层（启动/截图/按键注入）
4. 实现感知层（截图转网格状态）
5. 实现决策层（规则寻路 + LLM 接口预留）
6. 实现动作层（事件注入/真实键盘双模式）
7. 实现预言层与测试场景
8. 实现测试运行器与报告生成
9. 编写 main.py CLI 入口与 README
10. 运行演示并生成测试报告

## 8. 验证方式

- `pytest tests/`：Agent 各层单元测试通过
- `python main.py --scenario all --headless`：全部场景运行并生成 `report/report.md`
- 人工查看报告：5 个场景通过率、断言明细、过程截图
