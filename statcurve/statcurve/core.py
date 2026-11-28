"""statcurve 核心 API（初始未实现，仅标准库）。"""


class StatCurve:
    def __init__(self, segments):
        """构造"""
        raise NotImplementedError

    def value(self, level):
        """属性值"""
        raise NotImplementedError

    def marginal(self, level):
        """边际收益"""
        raise NotImplementedError
