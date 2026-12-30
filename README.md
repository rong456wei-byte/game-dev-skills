# 游戏研发 Skills

这 8 个 Codex 技能覆盖游戏策划、资源推演、玩家决策、试玩与研发复盘。可以按任务单独使用，也可以用 `$game-skill` 联合评审同一个功能。

## 按任务选技能

| 要解决的问题 | 技能 | 调用名 |
| --- | --- | --- |
| 一个功能需要哪些最小验证步骤？ | [游戏研发联合评审](skills/game-skill/SKILL.md) | `$game-skill` |
| 为了验证核心假设，哪些需求可以删掉？ | [游戏策划 MVP 需求](skills/game-design-mvp/SKILL.md) | `$game-design-mvp` |
| 哪个选择会让玩家失去达标机会？ | [资源路径检查](skills/game-resource-path/SKILL.md) | `$game-resource-path` |
| 玩家在点击前能看懂代价和后果吗？ | [玩家决策评审](skills/game-choice-review/SKILL.md) | `$game-choice-review` |
| 怎样区分盲玩、知情续玩和规则复测？ | [试玩实验设计](skills/game-test-protocol/SKILL.md) | `$game-test-protocol` |
| 怎样探索陌生游戏、积累规则并跨对话续玩？ | [模拟真人游戏测试](skills/game-playtest/SKILL.md) | `$game-playtest` |
| 哪些调整可以提前交付可测版本？ | [研发交付复盘](skills/game-delivery-review/SKILL.md) | `$game-delivery-review` |
| 怎样把一次纠错提炼为可复用规则？ | [研发经验提炼](skills/game-skill-distill/SKILL.md) | `$game-skill-distill` |

## 在另一个 Codex 环境中安装

这是[公开仓库](https://github.com/rong456wei-byte/game-dev-skills)，无需登录 GitHub。把下面这段话复制到能访问 GitHub 的 Codex 环境即可发起安装。

```text
请用 $skill-installer 从 https://github.com/rong456wei-byte/game-dev-skills 安装 skills/ 下的全部 8 个技能。
使用 --method download 直接下载，按原目录名并列安装。先检查并跳过已安装的同名技能，最后确认 game-skill 能读取五个专项技能。
```

批量安装时，传给 `install-skill-from-github.py` 的完整参数如下。

```text
--url https://github.com/rong456wei-byte/game-dev-skills --method download --path skills/game-skill skills/game-choice-review skills/game-resource-path skills/game-test-protocol skills/game-delivery-review skills/game-skill-distill skills/game-design-mvp skills/game-playtest
```

## 手动安装与调用

下载或克隆仓库，将 [skills](skills/) 下需要的 `game-*` 文件夹完整复制到个人技能目录 `~/.agents/skills/`，在 Windows 上对应 `%USERPROFILE%\.agents\skills\`。如果已经安装同名技能，先检查已有版本，避免重复安装或覆盖本地修改。

联合评审通过相对路径读取资源路径检查、玩家决策评审、试玩实验设计、研发交付复盘和研发经验提炼。使用该入口时，请将这六个文件夹放在同一层。游戏策划 MVP 需求和模拟真人游戏测试可独立使用。

在新会话里输入技能调用名和要检查的材料，例如

> $game-skill 玩家在新手阶段既能购买装饰，又要收集木材建仓。请检查提前购买是否会卡住主线，并设计一次最小试玩验证。

## 从第一次探索到下一次续玩

> $game-playtest 试玩这款陌生游戏，尝试完成第一章。边玩边记录规则、资源来源和卡点，在项目根目录保存游戏知识库与交接。

> $game-playtest 用上次的游戏 ID 和知识库继续。先核对当前存档与构建，换包后优先复核下一步要用的规则。

> $game-test-protocol 验证新玩家能否找到激活入口。把首次无帮助操作与读过记录的复测分开，写出能推翻旧结论的对照。

使用同一工作区的 `PlaytestKnowledge/<游戏ID>/`，或指定同一个可访问的库根目录。记录保留在本地，安装技能不会带走游戏数据。脚本与无 Python 时的记录方式见[知识库与续玩说明](skills/game-playtest/references/knowledge.md)。纯盲玩先隔离历史解法。

## 运行示例

在仓库根目录执行以下命令。示例仅使用仓库内的测试数据。

```sh
python skills/game-resource-path/scripts/reach.py skills/game-resource-path/assets/orders.json
python skills/game-resource-path/scripts/reach.py skills/game-resource-path/assets/orders.json --first D
python skills/game-playtest/scripts/playtest.py ledger skills/game-playtest/assets/ledger-example.csv --run example --resource 木材 --at 7 --need 50
```

第一条命令会找到订单路径 `B → C`。第二条将首选固定为 `D`，此时目标不可达。第三条会算出建仓前缺少 20 木材，并列出可选支出。

Unity 离线演示、项目接入和回归测试步骤见[接入与执行](skills/game-playtest/references/execution.md)。模拟结果可用于定位问题，真人体验仍需通过实际试玩验证。
