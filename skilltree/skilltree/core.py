"""skilltree 核心 API（初始未实现，仅标准库）。"""


class SkillTree:
    def __init__(self, nodes, prereq):
        """构造"""
        raise NotImplementedError

    def unlock(self, points):
        """最优解锁"""
        raise NotImplementedError

    def topo(self):
        """解锁序"""
        raise NotImplementedError
