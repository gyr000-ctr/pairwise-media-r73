# craftqueue

## 题面（可直接粘贴）

制作队列（时间线 + 取消返还）。约束：制作完成时刻为累计时间且与解析式 ≤1e-9；取消后按进度比例返还材料且总量守恒（≤1e-12）；队列容量受限且溢出拒绝；同优先级按加入序（稳定）；1 万次操作不超过 400 ms；非法容量可区分报错。 工作目录为仓库内的 craftqueue/。 验收：cd craftqueue && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd craftqueue && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
