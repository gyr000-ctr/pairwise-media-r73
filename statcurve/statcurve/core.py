"""statcurve 核心 API（仅使用 Python 标准库）。

分段幂函数属性成长曲线。

每个分段为三元组 ``(level, value, exponent)``，其中 ``(level, value)`` 是
曲线必须通过的锚点，``exponent`` 是从该锚点出发的幂函数指数。

内部段（锚点 i 与 i+1 之间）::

    v(x) = value_i + c_i * (x - level_i) ** exponent_i
    c_i   = (value_{i+1} - value_i) / (level_{i+1} - level_i) ** exponent_i

因此曲线在锚点处连续，一阶导为
``c_i * exponent_i * (x - level_i) ** (exponent_i - 1)``，恒非负。

末尾段从最后一个锚点延伸至无穷，沿用同一幂函数形式，系数通过与上一段的
一阶导尺度衔接确定；其指数限定在 (0, 1]，故等级超过 50 后边际收益单调
不增（收益递减）。
"""

import bisect
import math
from numbers import Real

__all__ = [
    "StatCurve",
    "StatCurveError",
    "InvalidSegmentError",
    "InvalidLevelError",
]

_DERIV_TOL = 1e-12
_ANCHOR_TOL = 1e-9
_DIMINISH_LEVEL = 50.0


class StatCurveError(ValueError):
    """StatCurve 相关错误的基类，同时也是 ValueError。"""


class InvalidSegmentError(StatCurveError):
    """非法分段配置（空序列、锚点乱序、非法数值等）。"""


class InvalidLevelError(StatCurveError):
    """非法等级查询（非数值、NaN/inf、低于最低等级）。"""


def _finite_real(x, what, err_type):
    """把 x 转成有限 float，失败时抛出 err_type（StatCurveError 子类）。"""
    if isinstance(x, bool) or not isinstance(x, Real):
        raise err_type(f"{what}必须为实数，得到 {type(x).__name__}")
    xf = float(x)
    if not math.isfinite(xf):
        raise err_type(f"{what}必须为有限实数，得到 {x!r}")
    return xf


class StatCurve:
    """分段幂函数属性成长曲线。

    参数
    ----
    segments: 非空的 ``(level, value, exponent)`` 三元组序列，要求：
      * level 为正且严格递增；
      * value 单调不减（保证每段系数非负、一阶导非负）；
      * exponent 为正；覆盖等级超过 50 的段（含延伸至无穷的尾段）
        exponent 必须 <= 1，以保证收益递减。
    """

    def __init__(self, segments):
        try:
            raw = list(segments)
        except TypeError as exc:
            raise InvalidSegmentError("segments 必须为分段三元组序列") from exc
        if not raw:
            raise InvalidSegmentError("至少需要一个分段锚点")

        levels = []
        values = []
        exponents = []
        for idx, seg in enumerate(raw):
            try:
                l, v, p = seg
            except (TypeError, ValueError) as exc:
                raise InvalidSegmentError(
                    f"第 {idx} 个分段必须是 (level, value, exponent) 三元组"
                ) from exc
            l = _finite_real(l, f"分段 {idx} 的 level", InvalidSegmentError)
            v = _finite_real(v, f"分段 {idx} 的 value", InvalidSegmentError)
            p = _finite_real(p, f"分段 {idx} 的 exponent", InvalidSegmentError)

            if l <= 0.0:
                raise InvalidSegmentError(
                    f"分段 {idx} 的 level 必须为正数，得到 {l!r}"
                )
            if levels and l <= levels[-1]:
                raise InvalidSegmentError(
                    f"分段 level 必须严格递增：{l!r} 未大于 {levels[-1]!r}"
                )
            if values and v + _ANCHOR_TOL < values[-1]:
                raise InvalidSegmentError(
                    f"分段 {idx} 的锚点 value 必须单调不减："
                    f"{v!r} < {values[-1]!r}"
                )
            if p <= 0.0:
                raise InvalidSegmentError(
                    f"分段 {idx} 的 exponent 必须为正数，得到 {p!r}"
                )

            levels.append(l)
            values.append(v)
            exponents.append(p)

        n = len(levels)

        # 收益递减：覆盖 level > 50 的内部段指数必须 <= 1；
        # 尾段延伸至无穷，恒受此约束。
        for i in range(n - 1):
            if levels[i + 1] > _DIMINISH_LEVEL and exponents[i] > 1.0:
                raise InvalidSegmentError(
                    f"分段 {i} 覆盖等级超过 50，exponent 必须 <= 1 以保证收益递减"
                )
        if exponents[-1] > 1.0:
            raise InvalidSegmentError(
                f"尾段 exponent 必须在 (0, 1] 以保证收益递减，得到 {exponents[-1]!r}"
            )

        # 内部段系数：由两端锚点唯一确定。
        coeffs = [0.0] * n
        for i in range(n - 1):
            span = levels[i + 1] - levels[i]
            c = (values[i + 1] - values[i]) / span ** exponents[i]
            if c < -_DERIV_TOL:
                raise InvalidSegmentError(
                    f"分段 {i} 系数为负（{c!r}），一阶导无法非负"
                )
            coeffs[i] = c

        # 尾段系数：与上一段末端导数的尺度衔接（c_n * p_n = 左侧末端导数）；
        # 仅一个锚点时取单位系数。
        if n == 1:
            coeffs[0] = 1.0
        else:
            span = levels[-1] - levels[-2]
            left_deriv = (
                coeffs[-2]
                * exponents[-2]
                * span ** (exponents[-2] - 1.0)
            )
            coeffs[-1] = left_deriv / exponents[-1]
        if coeffs[-1] < -_DERIV_TOL:
            raise InvalidSegmentError("尾段系数为负，一阶导无法非负")

        # 显式锚点残差校验（解析构造残差为 0，此处做数值防御）。
        for i in range(n - 1):
            span = levels[i + 1] - levels[i]
            residual = (
                values[i] + coeffs[i] * span ** exponents[i] - values[i + 1]
            )
            if abs(residual) > _ANCHOR_TOL:
                raise InvalidSegmentError(
                    f"锚点 level={levels[i + 1]} 残差 {residual!r} 超过 "
                    f"{_ANCHOR_TOL}"
                )

        # level > 50 区域内，锚点处边际收益不得向上跳变，
        # 否则破坏“边际收益单调下降”。
        for i in range(1, n):
            if levels[i] <= _DIMINISH_LEVEL:
                continue
            span_l = levels[i] - levels[i - 1]
            deriv_left = (
                coeffs[i - 1]
                * exponents[i - 1]
                * span_l ** (exponents[i - 1] - 1.0)
            )
            if exponents[i] < 1.0:
                # 右侧段在起点处有垂直切线，导数为 +inf，必然向上跳变。
                deriv_right = math.inf
            else:
                deriv_right = coeffs[i] * exponents[i]
            if deriv_right > deriv_left + _DERIV_TOL:
                raise InvalidSegmentError(
                    f"锚点 level={levels[i]} 处边际收益向上跳变，破坏收益递减"
                )

        self._levels = levels
        self._values = values
        self._exponents = exponents
        self._coeffs = coeffs

    # ------------------------------------------------------------------
    def _check_level(self, level):
        if isinstance(level, bool) or not isinstance(level, Real):
            raise InvalidLevelError(
                f"level 必须为实数，得到 {type(level).__name__}"
            )
        x = float(level)
        if not math.isfinite(x):
            raise InvalidLevelError(f"level 必须为有限实数，得到 {level!r}")
        return x

    def _segment_index(self, x):
        idx = bisect.bisect_right(self._levels, x) - 1
        if idx < 0:
            raise InvalidLevelError(
                f"level={x!r} 低于最低等级 {self._levels[0]}"
            )
        return idx

    def value(self, level):
        """返回等级 level 对应的属性值（float）。"""
        x = self._check_level(level)
        i = self._segment_index(x)
        offset = x - self._levels[i]
        return float(
            self._values[i] + self._coeffs[i] * offset ** self._exponents[i]
        )

    def marginal(self, level):
        """返回等级 level 处的边际收益（一阶导，float）。"""
        x = self._check_level(level)
        i = self._segment_index(x)
        offset = x - self._levels[i]

        # 锚点处取左侧段的末端导数，避免 p < 1 时的垂直切线奇点；
        # 首锚点没有左侧段时才允许返回 +inf。
        if offset == 0.0 and i > 0:
            j = i - 1
            span = self._levels[i] - self._levels[j]
            p = self._exponents[j]
            return float(self._coeffs[j] * p * span ** (p - 1.0))

        p = self._exponents[i]
        if offset == 0.0 and p < 1.0:
            return math.inf
        return float(self._coeffs[i] * p * offset ** (p - 1.0))
