"""inventoryslot 核心 API（初始未实现，仅标准库）。"""


class InvSlot:
    def __init__(self, slots, capacity):
        """构造"""
        raise NotImplementedError

    def fill(self, items):
        """装填"""
        raise NotImplementedError

    def value(self, items):
        """总价值"""
        raise NotImplementedError
