# spawnbudget

## 题面（可直接粘贴）

刷怪预算（时间窗 + 上限约束）。约束：每个时间窗内刷怪数不超过上限（≤1e-12 违反量）；预算按难度曲线分配且与解析式 ≤1e-9；种类 ≤6 时与整数规划最优对照（价值差 ≤0）；窗口边界处的样本归属规则确定（左闭右开）；1 万窗不超过 500 ms；非法上限可区分报错。 工作目录为仓库内的 spawnbudget/。 验收：cd spawnbudget && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd spawnbudget && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
