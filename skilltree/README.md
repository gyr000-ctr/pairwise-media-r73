# skilltree

## 题面（可直接粘贴）

技能树（前置 + 点数预算）。约束：解锁顺序必须满足全部前置（拓扑序可校验）；在给定点数下最大化收益与背包 DP 最优对照（点差 ≤0，点数 ≤12 时）；前置成环报错；已解锁节点不重复扣点（≤1e-12）；1 万节点不超过 600 ms；非法点数可区分报错。 工作目录为仓库内的 skilltree/。 验收：cd skilltree && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd skilltree && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
