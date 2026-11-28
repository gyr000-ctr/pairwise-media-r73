# inventoryslot

## 题面（可直接粘贴）

背包格位（多维约束 + 装填）。约束：装填后每格不超容量且总重不超过负重（≤1e-12）；装填策略使总价值不劣于贪心（价值差 ≥0）；格位为空时可再次装填（可测）；同价值按物品名稳定排序；1 万物品不超过 500 ms；非法容量可区分报错。 工作目录为仓库内的 inventoryslot/。 验收：cd inventoryslot && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd inventoryslot && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
