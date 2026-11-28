"""craftqueue 核心 API（初始未实现，仅标准库）。"""


class CraftQueue:
    def __init__(self, slots):
        """构造"""
        raise NotImplementedError

    def add(self, name, dur, cost):
        """加入"""
        raise NotImplementedError

    def tick(self, dt):
        """推进"""
        raise NotImplementedError

    def cancel(self, name):
        """取消"""
        raise NotImplementedError
