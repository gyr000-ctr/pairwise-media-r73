# statcurve

## 题面（可直接粘贴）

属性成长曲线（分段 + 收益递减）。约束：曲线分段连续且一阶导非负（≤1e-12）；每段内为幂函数且与解析式 ≤1e-9；等级 >50 时收益递减生效（边际收益单调下降）；曲线通过全部锚点（≤1e-9）；1 万次求值不超过 200 ms；非法段可区分报错。 工作目录为仓库内的 statcurve/。 验收：cd statcurve && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd statcurve && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：游戏开发
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
