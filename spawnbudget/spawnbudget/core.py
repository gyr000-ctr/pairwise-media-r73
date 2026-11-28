"""spawnbudget 核心 API（仅使用 Python 标准库）。

时间窗模型
----------
- 时间轴按固定宽度 ``window`` 切窗，窗口编号为非负整数 ``k``。
- 归属规则为**左闭右开**：窗口 ``k`` 覆盖 ``[k*window, (k+1)*window)``，
  边界样本 ``t == k*window`` 归属窗口 ``k``（见 :meth:`SpawnBudget.window_at`）。

预算模型
--------
- 难度曲线 ``curve(w)`` 给出窗口 ``w`` 的相对难度。
- 解析预算（闭式解）::

      B(w) = cap * curve(w) / curve(0)

  即以最易窗口（w=0）可用满额 ``cap`` 为锚点，按难度比例分配。
- 窗口 ``w`` 的整数刷怪名额为 ``min(cap, floor(B(w)))``（浮点容差 1e-9）。

种类与整数规划
--------------
- ``types`` 给出怪物种类，每项为价值（权重 1）或 ``(权重, 价值)``。
- 每个窗口在名额约束下最大化总价值，等价于（无界）整数背包，
  用 DP 求最优；种类数 <= 6 时可与暴力整数规划枚举逐窗对照。
"""

import math

# 违反量容忍度（题面 <=1e-12）
_EPS = 1e-12
# 解析式对照容忍度（题面 <=1e-9）
_ANALYTIC_EPS = 1e-9


def _is_real(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


class SpawnBudget:
    """刷怪预算：时间窗 + 上限约束下的确定性刷怪计划。"""

    def __init__(self, window, cap, curve, types=None):
        # --- 非法参数可区分报错：类型错误 TypeError，取值错误 ValueError ---
        if not _is_real(window):
            raise TypeError("window 必须为正数值（int/float）")
        if not math.isfinite(window) or window <= 0.0:
            raise ValueError("window 必须为正数，收到 %r" % (window,))

        if isinstance(cap, bool) or not isinstance(cap, int):
            raise TypeError("cap 必须为正整数")
        if cap <= 0:
            raise ValueError("cap 必须为正整数，收到 %r" % (cap,))

        if not callable(curve):
            raise TypeError("curve 必须是可调用对象 curve(w)")

        self.window = float(window)
        self.cap = int(cap)
        self._curve = curve
        self.types = self._normalize_types(types)

        # 背包 DP 只依赖容量，按 cap 全量计算一次后所有窗口复用
        self._dp = None
        self._choice = None
        self._c0 = None  # curve(0) 懒缓存，避免万窗规模下重复求值

    # ------------------------------------------------------------------ #
    # 构造辅助
    # ------------------------------------------------------------------ #
    @staticmethod
    def _normalize_types(types):
        """归一化为 [(正整数权重, 浮点价值), ...]；None 表示单一普通怪。"""
        if types is None:
            return [(1, 1.0)]
        if isinstance(types, str) or not isinstance(types, (list, tuple)):
            raise TypeError("types 必须是种类规格序列")
        normalized = []
        for spec in types:
            if _is_real(spec):
                weight, value = 1, float(spec)
            elif isinstance(spec, (list, tuple)) and len(spec) == 2:
                weight, value = spec
                if isinstance(weight, bool) or not isinstance(weight, int) or weight <= 0:
                    raise ValueError("种类权重必须为正整数，收到 %r" % (weight,))
                if not _is_real(value) or not math.isfinite(value):
                    raise ValueError("种类价值必须为有限数值，收到 %r" % (value,))
                value = float(value)
            else:
                raise ValueError("种类规格须为价值数值或 (权重, 价值)，收到 %r" % (spec,))
            if value < 0.0:
                raise ValueError("种类价值不可为负，收到 %r" % (value,))
            normalized.append((weight, value))
        if not normalized:
            raise ValueError("types 不可为空序列")
        return normalized

    @staticmethod
    def _check_n(n):
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError("n 必须为正整数")
        if n <= 0:
            raise ValueError("n 必须为正整数，收到 %r" % (n,))

    # ------------------------------------------------------------------ #
    # 预算（解析式）
    # ------------------------------------------------------------------ #
    def budget(self, w):
        """窗口 ``w`` 的解析预算 B(w) = cap * curve(w) / curve(0)。"""
        if not _is_real(w):
            raise TypeError("窗口序号 w 必须为数值")
        if math.isnan(w):
            raise ValueError("窗口序号 w 不可为 NaN")
        if w < 0:
            raise ValueError("窗口序号 w 不可为负，收到 %r" % (w,))

        if self._c0 is None:
            c0 = self._curve(0)
            if not _is_real(c0) or not math.isfinite(c0) or c0 <= 0:
                raise ValueError("curve(0) 必须为正有限数值，收到 %r" % (c0,))
            self._c0 = float(c0)
        cw = self._curve(w)
        if not _is_real(cw) or not math.isfinite(cw):
            raise ValueError("curve(w) 返回值必须为有限数值，收到 %r" % (cw,))
        return float(self.cap) * float(cw) / self._c0

    def _slots(self, w):
        """窗口 w 的整数名额：min(cap, floor(B(w)))，带 1e-9 浮点容差。"""
        raw = math.floor(self.budget(w) + _ANALYTIC_EPS)
        if raw < 0:
            raw = 0
        return min(self.cap, raw)

    # ------------------------------------------------------------------ #
    # 整数规划（每窗口背包 DP，全量计算一次）
    # ------------------------------------------------------------------ #
    def _build_dp(self):
        cap = self.cap
        dp = [0.0] * (cap + 1)
        # choice[c]：容量 c 时最后选中的种类下标；-1 表示该单位留空
        choice = [-1] * (cap + 1)
        types = self.types
        for c in range(1, cap + 1):
            best = dp[c - 1]
            best_type = -1
            for ti, (weight, value) in enumerate(types):
                if weight <= c:
                    candidate = dp[c - weight] + value
                    # 严格大于：同价值时下标小者优先，保证确定性
                    if candidate > best:
                        best, best_type = candidate, ti
            dp[c] = best
            choice[c] = best_type
        self._dp, self._choice = dp, choice

    def _alloc_window(self, slots):
        """单窗口最优种类计数（长度 = len(types) 的 list[int]）。"""
        if self._dp is None:
            self._build_dp()
        counts = [0] * len(self.types)
        c = slots
        while c > 0:
            ti = self._choice[c]
            if ti < 0:
                c -= 1
                continue
            counts[ti] += 1
            c -= self.types[ti][0]
        return counts

    # ------------------------------------------------------------------ #
    # 计划
    # ------------------------------------------------------------------ #
    def allocation(self, n):
        """逐窗口的种类计数矩阵：``allocation()[w][t]`` 为窗口 w 中种类 t 的数量。"""
        self._check_n(n)
        matrix = []
        for w in range(n):
            matrix.append(self._alloc_window(self._slots(w)))
        return matrix

    def plan(self, n):
        """返回前 ``n`` 个窗口的刷怪计划。

        形式为窗口编号组成的 ``list[int]``（按窗口升序），某编号出现次数即
        该窗口刷怪数，天然满足每窗不超过 ``cap``；结果确定、无随机成分。
        """
        self._check_n(n)
        out = []
        for w in range(n):
            slots = self._slots(w)
            if slots:
                out.extend([w] * slots)
        return out

    def violations(self, plan):
        """总违反量（float）：所有窗口超出 ``cap`` 的数量之和，合法计划为 0.0。"""
        total = 0.0
        for w, count in self._count_by_window(plan).items():
            if count > self.cap:
                total += float(count - self.cap)
        return total

    def value(self, plan):
        """计划/分配矩阵的总价值（float）。"""
        matrix = self._as_matrix(plan)
        total = 0.0
        for counts in matrix:
            for ti, cnt in enumerate(counts):
                total += cnt * self.types[ti][1]
        return float(total)

    # ------------------------------------------------------------------ #
    # 窗口归属：左闭右开 [k*window, (k+1)*window)
    # ------------------------------------------------------------------ #
    def window_at(self, t):
        """时刻 ``t`` 所属窗口编号；边界 ``k*window`` 归属窗口 ``k``。"""
        if not _is_real(t):
            raise TypeError("时刻 t 必须为数值")
        if not math.isfinite(t):
            raise ValueError("时刻 t 必须有限，收到 %r" % (t,))
        if t < 0:
            raise ValueError("时刻 t 不可为负，收到 %r" % (t,))
        q = t / self.window
        idx = math.floor(q)
        # 浮点修正：本应落在整数边界上、因舍入略小的样本归到边界右侧窗口
        if idx + 1 - q <= _EPS:
            idx += 1
        return idx

    def assign(self, times):
        """批量将时刻样本映射到窗口编号（左闭右开）。"""
        return [self.window_at(t) for t in times]

    # ------------------------------------------------------------------ #
    # 输入形态兼容
    # ------------------------------------------------------------------ #
    def _as_window_seq(self, plan):
        """统一抽取 (窗口编号, 种类下标|None) 序列。"""
        if isinstance(plan, str) or not isinstance(plan, (list, tuple)):
            raise TypeError("plan 必须是序列")
        seq = []
        for item in plan:
            if isinstance(item, (list, tuple)):
                if len(item) < 1 or not isinstance(item[0], int) or isinstance(item[0], bool):
                    raise ValueError("计划元素 (窗口, 种类) 的窗口编号必须为 int")
                seq.append(item[0])
            elif isinstance(item, int) and not isinstance(item, bool):
                seq.append(item)
            else:
                raise ValueError("计划元素必须为窗口编号 int 或 (窗口, 种类) 元组")
        return seq

    def _count_by_window(self, plan):
        """把扁平计划 / (w, t) 元组计划 / 计数矩阵统一成 {窗口: 刷怪数}。"""
        if isinstance(plan, str) or not isinstance(plan, (list, tuple)):
            raise TypeError("plan 必须是序列")
        counts = {}
        if plan and isinstance(plan[0], (list, tuple)) and not isinstance(plan[0], tuple):
            # 计数矩阵：第 w 行是窗口 w 的各类型数量
            for w, row in enumerate(plan):
                counts[w] = sum(int(c) for c in row)
            return counts
        for w in self._as_window_seq(plan):
            counts[w] = counts.get(w, 0) + 1
        return counts

    def _as_matrix(self, plan):
        """把各种计划形态转成逐窗口种类计数矩阵。"""
        if isinstance(plan, str) or not isinstance(plan, (list, tuple)):
            raise TypeError("plan 必须是序列")
        if plan and isinstance(plan[0], list):
            return [list(row) for row in plan]
        k = len(self.types)
        per_window = {}
        for item in plan:
            if isinstance(item, tuple):
                w, ti = item[0], item[1]
            else:
                w, ti = item, 0
            row = per_window.setdefault(w, [0] * k)
            row[ti] += 1
        if not per_window:
            return []
        return [per_window.get(w, [0] * k) for w in range(max(per_window) + 1)]
