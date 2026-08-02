# 如何适配测试其他游戏

> 本指南说明游戏测试 Agent 的架构契约，以及如何接入一款新游戏。

## 1. 架构总览：Agent 与游戏的契约

```
┌─────────────────────────────────────────────────────────────┐
│  Agent 侧（基本不用改）                                       │
│                                                             │
│  agent/oracle.py      TestScenario（断言 + 场景驱动）          │
│  agent/decision.py    DecisionProvider（决策器，可选）          │
│  agent/test_runner.py TestRunner（场景执行器）                 │
│  report/reporter.py   Reporter（JSON/Markdown 报告）           │
└─────────────────────────────────────────────────────────────┘
                          │ 依赖以下三个契约
┌─────────────────────────────────────────────────────────────┐
│ 游戏适配层（接入新游戏时替换）                                  │
│                                                             │
│  core/game_interface.py   GameInterface（生命周期/观测/动作）   │
│  agent/perception.py      Perception（截图 → 网格观察）        │
│  game/xxx.py              被测试游戏实现                        │
└─────────────────────────────────────────────────────────────┘
```

Agent 只通过 **GameInterface 的三个通道**与游戏交互：

| 通道 | 方法 | 说明 |
|------|------|------|
| 生命周期 | `start()` / `reset()` / `stop()` / `step()` | 启停与推进一帧 |
| 观测 | `get_state()` / `capture_screen()` | 内部状态（高精度断言）+ 画面截图（视觉感知） |
| 动作 | `send_direction()` / `process_frame()` | 注入方向 / 推进完整一步 |

> 只要新游戏能实现这 3 个通道，Agent 的决策、断言、报告逻辑就全部复用。

## 2. 需要替换的 3 个部分

### 2.1 游戏实现（`game/xxx.py`）

新游戏至少需要提供与 [`SnakeGame`](../game/snake.py:144) 等价的接口：

```python
class NewGame:
    def __init__(self, seed=0, headless=False, fps=8): ...   # 生命周期
    def reset(self, seed=None): ...                          # 重置一局
    def step(self): ...                                      # 推进一帧逻辑
    def render(self): ...                                    # 绘制画面（headless 画到离屏 Surface）
    def close(self): ...                                     # 释放资源
    def get_state(self) -> GameState: ...                    # 返回内部状态（含断言所需字段）
    def handle_event(self, event): ...                       # 处理键盘事件
    def set_direction(self, d): ...                          # 注入方向
    def tick(self): ...                                      # 窗口模式帧时钟
```

### 2.2 游戏接口层（`core/game_interface.py`）

将 `GameInterface` 内部对 `SnakeGame` 的引用换成新游戏，保持公开方法签名不变：

```python
from game.xxx import NewGame

def start(self):
    self.game = NewGame(seed=self.seed, headless=self.headless, fps=self.fps)

def reset(self, seed=None):
    if seed is not None:
        self.seed = seed
    self.game = NewGame(seed=self.seed, headless=self.headless, fps=self.fps)
```

若新游戏的"动作"不是方向而是按钮/组合键，则把 `send_direction` 改为语义化的动作接口
（例如 `press_action(action_id)`），并在 `GameInterface` 内做映射。

### 2.3 感知层（`agent/perception.py`）

`Perception.surface_to_grid` 把画面像素还原为网格观察。接入新游戏时重写它：

- 如果你的新游戏**也是基于网格渲染**（如俄罗斯方块、扫雷），只需改
  [`CELL` / `MARGIN` / 颜色常量](..//game/snake.py:78) 与映射逻辑。
- 如果游戏**不是网格**（如飞行射击、RPG），可把"网格观察"换成通用的
  **图像特征观察**：缩小分辨率 + 归一化像素数组，供决策层使用：

```python
class GenericObservation:
    """通用图像观察：像素特征 + 可选的手工特征。"""
    def __init__(self, features: np.ndarray, extra: dict = None):
        self.features = features   # (H, W, C) 或展平向量
        self.extra = extra or {}   # 例如 {score, lives, hp}

class Perception:
    def surface_to_observation(self, surface) -> GenericObservation:
        arr = pygame.surfarray.array3d(surface)
        # 缩放 / 灰度 / 归一化，产出特征
        return GenericObservation(features)
```

### 2.4 测试场景（`agent/oracle.py`）

在 [`agent/oracle.py`](../agent/oracle.py:177) 中新增场景，或参考现有 5 个场景改造：

```python
class NewGameScenario(TestScenario):
    name = "newgame_demo"
    description = "验证新游戏的基础规则"

    def setup(self, interface):
        # 构造前置状态（fixture），可选
        pass

    def choose_action(self, state, observation):
        # 根据状态返回动作；返回 None 表示不输入
        return Action.RIGHT

    def should_stop(self, state):
        return state.score >= 100   # 自定义结束条件

    def build_checks(self, initial_state, final_state):
        return [
            ("score_rule", lambda s: (s.score == s.foods_eaten * 10, "...")),
            ("alive", check_alive),
        ]
```

并在 `available_scenarios()` / `create_scenario()` 中注册新场景。

## 3. 三种接入场景（由易到难）

### 场景 A：自研 pygame 游戏（最容易）

直接新建 `game/xxx.py`，替换 `GameInterface` 引用，改写 `Perception` 的网格映射。
**当前项目就是这种情况** —— 游戏与 Agent 同进程，双通道观测都可用，测试最稳定。

### 场景 B：外部桌面游戏（窗口 + 截图）

- `headless=False` 用真实窗口（已有 `--window` 支持）。
- `capture_screen()` 改为 `pygame.image.load(pygame.display.get_surface())` 或直接截屏（Pillow `ImageGrab`）。
- `get_state()` 无法直读内部状态时：**退化为纯视觉断言** —— 只依赖 `Perception` 的识别结果
  判断存活/得分，预言层精度下降（可接受，这是真实 Agent 的常态）。
- 动作通道用 `pyautogui`（已有 `--action-mode real`）。

### 场景 C：网页游戏（Selenium / Playwright）

- 新增一个 `WebGameInterface`，实现同样的 3 个通道：
  - `capture_screen()` → 浏览器元素 `.screenshot()`
  - `step()` → 等待一帧间隔
  - `send_action()` → Selenium 发送按键 / 点击
- 感知层直接用截图识别；断言层用视觉 + DOM 双重校验。
- `GameInterface` 本就是抽象约定，新增一个实现即可，`TestRunner` 无需改动。

## 4. 保持不变的接口（Agent 侧零改动）

| 模块 | 类/函数 | 契约 |
|------|---------|------|
| [`agent/test_runner.py`](../agent/test_runner.py:35) | `TestRunner` | 通过 `RunnerConfig` 配置，驱动所有场景 |
| [`agent/oracle.py`](../agent/oracle.py:102) | `TestScenario` | `setup/choose_action/should_stop/build_checks/run` |
| [`agent/decision.py`](../agent/decision.py:21) | `DecisionProvider` | `decide(observation) -> Optional[Action]` |
| [`report/reporter.py`](../report/reporter.py:20) | `Reporter` | 输入 `ScenarioResult` 列表，输出报告 |
| [`main.py`](../main.py:41) | `main` | CLI 入口，组合以上全部 |

## 5. 最小改造清单（checklist）

- [ ] 新建 `game/xxx.py`，实现 5 个生命周期方法 + `get_state()`
- [ ] `core/game_interface.py` 中把 `SnakeGame` 换成 `NewGame`
- [ ] `agent/perception.py` 重写 `surface_to_grid`（或换成特征观察）
- [ ] `agent/oracle.py` 新增场景并注册
- [ ] `agent/decision.py` 若动作语义不同，更新 `Action` 定义
- [ ] 运行 `python main.py --window --scenario <新场景> --fps 8` 验证
- [ ] 运行 `pytest tests/` 确认 Agent 侧单测不受影响
