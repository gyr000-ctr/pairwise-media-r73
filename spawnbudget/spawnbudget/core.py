"""spawnbudget 核心 API（初始未实现，仅标准库）。"""


class SpawnBudget:
    def __init__(self, window, cap, curve):
        """构造"""
        raise NotImplementedError

    def plan(self, n):
        """计划"""
        raise NotImplementedError

    def violations(self, plan):
        """违反量"""
        raise NotImplementedError
