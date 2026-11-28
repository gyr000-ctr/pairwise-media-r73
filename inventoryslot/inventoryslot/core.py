"""inventoryslot 核心 API（仅标准库）。

模型：一个背包由固定数量的格位组成，每个格位有相同的容量上限。
物品以 ``(name, weight, value)`` 三元组表示。``fill`` 在当前格位
余量之上继续装填（格位为空时自然可以再次装填），并返回全部格位
（含空格位）的快照。

约束：
- 装填后每个格位的总重量不超过容量（含 1e-12 浮点容差）；
- 全部格位的总重量不超过整体负重 ``slots * capacity``；
- 装填总价值不劣于贪心基线（``fill`` 在多种装填策略中取最优，
  其中包含与 ``greedy`` 完全相同的策略，因此价值差恒 >= 0）；
- 同价值物品按物品名稳定排序（Python 排序稳定性保证并列项的
  原始相对次序不变）。
"""

import heapq
import math

_EPS = 1e-12


class InvSlotError(ValueError):
    """inventoryslot 所有参数错误的基类（仍是 ValueError）。"""


class SlotCountError(InvSlotError):
    """格位数量非法（非正整数）。"""


class CapacityError(InvSlotError):
    """格位容量非法（非正数、NaN/无穷等）。"""


class ItemError(InvSlotError):
    """物品列表非法（为空或结构不合法）。"""


def _is_real_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) \
        and math.isfinite(x)


class InvSlot:
    def __init__(self, slots, capacity):
        """构造 ``slots`` 个容量为 ``capacity`` 的格位。

        两类非法参数抛出可区分的异常子类（均为 ValueError）：
        格位数量非法抛 :class:`SlotCountError`，容量非法抛
        :class:`CapacityError`。
        """
        if not isinstance(slots, int) or isinstance(slots, bool) or slots <= 0:
            raise SlotCountError(
                "slots must be a positive integer, got %r" % (slots,))
        if not _is_real_number(capacity) or capacity <= 0:
            raise CapacityError(
                "capacity must be a positive finite number, got %r"
                % (capacity,))

        self.slots = slots
        self.capacity = capacity
        # 每个格位已装入的物品与剩余容量
        self._cells = [[] for _ in range(slots)]
        self._remaining = [float(capacity)] * slots

    # ------------------------------------------------------------------
    # 校验
    # ------------------------------------------------------------------
    @staticmethod
    def _validate_items(items):
        if items is None or not isinstance(items, (list, tuple)) or len(items) == 0:
            raise ItemError("items must be a non-empty sequence of "
                            "(name, weight, value) tuples")
        for item in items:
            if not isinstance(item, (list, tuple)) or len(item) != 3:
                raise ItemError(
                    "each item must be a (name, weight, value) tuple, got %r"
                    % (item,))
            name, weight, value = item
            if not _is_real_number(weight) or weight < 0:
                raise ItemError(
                    "item %r has an illegal weight: %r" % (name, weight))
            if not _is_real_number(value):
                raise ItemError(
                    "item %r has an illegal value: %r" % (name, value))

    # ------------------------------------------------------------------
    # 装填
    # ------------------------------------------------------------------
    def _pack(self, ordered, remaining):
        """按给定物品顺序，用最差适配（装入当前最空的格位）装填。

        基于最大堆，单次装填 O(n log s)。返回 (各格位新装入的物品,
        新剩余容量, 新装入总价值)。不修改实例状态。
        """
        rem = list(remaining)
        # 堆元素 (-剩余容量, 格位下标)，容量相同时下标小者优先，保证确定性
        heap = [(-rem[i], i) for i in range(self.slots)]
        heapq.heapify(heap)
        placed = [[] for _ in range(self.slots)]
        total = 0.0

        for item in ordered:
            weight = item[1]
            neg_room, idx = heap[0]
            room = -neg_room
            if weight <= room + _EPS:
                # 最空格位都装得下 => 装入该格位；否则任何格位都装不下
                heapq.heapreplace(heap, (-(room - weight), idx))
                rem[idx] = room - weight
                placed[idx].append(item)
                total += item[2]

        return placed, rem, float(total)

    def fill(self, items):
        """装填物品，返回全部格位的快照（list[list[item]]）。

        物品按价值降序、同价值按物品名升序的稳定次序处理，并在多种
        装填次序/策略中取总价值最高者（并列时取确定性的首选策略），
        因此总价值不劣于 :meth:`greedy`。装不下的物品跳过；格位中
        已有的物品保留，空格位可继续装填。
        """
        self._validate_items(items)
        data = list(items)

        def density_key(item):
            w = item[1]
            d = item[2] / w if w > 0 else math.inf
            return (-d, item[0])

        orders = (
            # 规范次序：价值降序，同价值按物品名（稳定排序）
            sorted(data, key=lambda it: (-it[2], it[0])),
            # 性价比降序
            sorted(data, key=density_key),
            # 重量降序，利于腾出可用余量
            sorted(data, key=lambda it: (-it[1], it[0])),
        )

        base = list(self._remaining)
        best_placed = None
        best_remaining = None
        best_value = None

        for order in orders:
            placed, remaining, total = self._pack(order, base)
            # 严格大于才替换：并列时保留首个策略，结果确定
            if best_value is None or total > best_value:
                best_placed = placed
                best_remaining = remaining
                best_value = total

        for idx, cell_items in enumerate(best_placed):
            if cell_items:
                self._cells[idx].extend(cell_items)
        self._remaining = best_remaining

        # 返回快照，外部修改不影响内部状态
        return [list(cell) for cell in self._cells]

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------
    def value(self, items):
        """总价值（float）。

        接受扁平的物品列表、``fill`` 返回的嵌套格位结构以及空列表，
        递归汇总每个 ``(name, weight, value)`` 三元组的价值。
        """
        total = 0.0
        if not items:
            return total
        stack = [items]
        while stack:
            node = stack.pop()
            for element in node:
                if isinstance(element, tuple):
                    total += float(element[2])
                elif isinstance(element, list):
                    stack.append(element)
        return float(total)

    def greedy(self, items):
        """贪心基线价值（float）。

        物品按价值降序、同价值按物品名升序稳定排序，依次装入当前
        最空且装得下的格位（最差适配），装不下则跳过。基于空背包
        计算，与实例当前状态无关。
        """
        if not items:
            return 0.0
        self._validate_items(items)
        ordered = sorted(items, key=lambda it: (-it[2], it[0]))
        empty = [float(self.capacity)] * self.slots
        _, _, total = self._pack(ordered, empty)
        return float(total)
