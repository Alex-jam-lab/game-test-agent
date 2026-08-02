# 游戏测试 Agent

一个用 Python 实现的"自动玩游戏并进行功能测试"的 Agent 演示项目。

Agent 通过 **视觉感知 → 决策 → 模拟输入 → 断言验证 → 报告输出** 的完整闭环，
自动游玩一个贪吃蛇示例游戏，并验证关卡逻辑、数值规则与碰撞行为。

## 特性

- 🎮 贪吃蛇示例游戏（pygame 实现，支持 headless 模式）
- 👁️ **双通道观测**：截图像素识别（像人类看画面）+ 内部状态直读（高精度断言）
- 🧠 **规则决策**：BFS 安全寻路 + 生存策略，不依赖任何外部 API
- 🤖 **LLM 预留接口**：决策层已定义统一抽象，可后续接入 Claude 等大模型
- 🎯 **5 个测试场景**：进食、撞墙、自撞、存活回归、固定种子回归
- 📊 **自动报告**：JSON + Markdown 双格式 + 过程截图

## 目录结构

```
.
├── game/snake.py          # 贪吃蛇示例游戏（被测试对象）
├── core/game_interface.py # 游戏接口层（启动/截图/按键注入）
├── agent/
│   ├── perception.py      # 感知层：截图 → 网格状态
│   ├── decision.py        # 决策层：BFS 寻路 + LLM 预留
│   ├── action.py          # 动作层：事件注入 / 真实键盘
│   ├── oracle.py          # 预言层：断言 + 测试场景
│   └── test_runner.py     # 测试运行器
├── report/reporter.py     # 报告生成（JSON / Markdown）
├── tests/                 # Agent 单元测试
├── main.py                # CLI 入口
└── requirements.txt
```

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 运行全部测试场景（默认 headless，无窗口）
python main.py

# 3. 查看报告
#    report/report.md  —— 人类可读
#    report/report.json —— 结构化数据
```

### 观看 pygame 窗口运行

```bash
# 以窗口模式运行，可看到蛇的实时移动（默认 8 fps）
python main.py --window

# 调快：快速完成所有场景（演示速度）
python main.py --window --fps 30

# 调慢：逐帧观察蛇的移动与决策
python main.py --window --fps 4

# 只看某个场景，便于聚焦观察
python main.py --window --scenario feed --fps 8
```

## CLI 参数

| 参数 | 说明 |
|------|------|
| `--scenario feed,wall` | 选择场景（`feed`/`wall`/`self`/`survival`/`regression`） |
| `--seed 42` | 固定随机种子（回归测试） |
| `--window` | 显示真实 pygame 窗口（默认 headless 无窗口） |
| `--fps 30` | 窗口模式演示帧率（默认 8；调大更快，调小更慢） |
| `--action-mode real` | 用 pyautogui 模拟真实键盘（需窗口） |
| `--no-screenshots` | 不保存过程截图 |
| `--report-dir out` | 自定义报告目录 |

示例：

```bash
python main.py --scenario feed,survival --seed 42
python main.py --window --action-mode real
python main.py --window --scenario feed --fps 12
python main.py --scenario wall --no-screenshots
```

## 测试场景说明

| 场景 | 目标 | 关键断言 |
|------|------|----------|
| `feed` | Agent 自动寻路吃食物 | 得分=食物×10、蛇长=3+食物、存活 |
| `wall` | 引导蛇撞墙 | 游戏结束且 reason=wall |
| `self` | 引导蛇自撞 | 游戏结束且 reason=self |
| `survival` | 自主运行 300 步 | 全程存活、数值规则一致 |
| `regression` | 固定种子回放 | 数值逻辑与预期一致 |

## 双通道观测原理

```
视觉通道（像人看画面）      状态通道（精确断言）
   截图 Surface       →   GameState
   ↓                        ↓
   颜色识别 → 网格矩阵      得分/长度/方向/碰撞
   ↓                        ↓
   决策层 BFS 寻路          预言层数值断言
```

## 扩展：接入 LLM

决策层定义了统一抽象 [`DecisionProvider`](agent/decision.py:28)：

```python
class LLMProvider(DecisionProvider):
    def decide(self, observation):
        # 在此调用 LLM API（输入截图 + 状态 JSON，输出方向）
        ...
```

将 `GridObservation` 与 `GameState` 序列化为 prompt / 图像，调用 Claude 等模型
返回 `UP/DOWN/LEFT/RIGHT` 即可完成替换。

## 测试 Agent 自身

```bash
pytest tests/
```

## 适配其他游戏

架构通过 [`GameInterface`](core/game_interface.py:26) 与具体游戏解耦，接入新游戏时
只需替换**游戏实现 + 感知器 + 测试场景**三部分，Agent 的决策、断言、报告逻辑全部复用。

详见 [《如何适配测试其他游戏》](plans/adapting-other-games.md)。
