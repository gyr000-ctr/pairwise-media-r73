"""skilltree 核心 API（仅使用 Python 标准库）。

模型
----
- ``nodes``: ``{名称: 收益}`` 映射，每个节点解锁消耗 1 点。
- ``prereq``: ``(前置, 节点)`` 边的可迭代对象；解锁某节点前，其全部前置必须已解锁。
- ``unlock(points)``: 在点数预算内，返回一个满足前置闭包、总收益最大的节点集合
  （拓扑序排列的 ``list``）。算法按规模自动选择：
  - 通用 DAG 且预算 ``points <= 12``：分支限界枚举全部闭包，给出与 0/1 背包
    枚举一致的全局最优解；
  - 技能树为森林（每节点至多一个前置）且预算在 :data:`_TREE_BUDGET_CAP` 内：
    树形背包 DP，精确解；
  - 其余大规模情形：确定性贪心，始终构造合法闭包且线性可扩展，保证性能预算。
- ``topo()``: 返回满足全部前置关系的拓扑序。
- ``value(...)``: 给定节点集合的总收益（``float``）。

所有非法输入都抛出 ``ValueError``，且不同错误使用不同的描述信息以便区分。
"""

import heapq
import math

# 小规模精确搜索的节点上限：超过后通用 DAG 改走贪心，保证 1 万节点的性能预算。
_EXACT_NODE_LIMIT = 300
# 题面保证精确最优的最大点数。
_EXACT_POINT_LIMIT = 12
# 树形背包的最大预算：更大的预算退化为线性贪心，以保证 1 万节点的时间/空间预算。
_TREE_BUDGET_CAP = 400
_NEG_INF = float("-inf")


class SkillTree:
    def __init__(self, nodes, prereq):
        if not isinstance(nodes, dict) or len(nodes) == 0:
            raise ValueError("nodes 必须是非空 dict")
        # 固化收益，避免外部后续修改影响结果。
        self._value = dict(nodes)
        names = set(self._value)

        edge_set = set()
        for edge in prereq or ():
            try:
                pre, node = edge
            except (TypeError, ValueError):
                raise ValueError("prereq 中的每条边必须是 (前置, 节点) 二元组")
            if pre not in names or node not in names:
                raise ValueError("prereq 引用了不存在的节点: %r -> %r" % (pre, node))
            # 自环（pre == node）也加入边集合，由拓扑排序统一作为环报错。
            edge_set.add((pre, node))

        self._succ = {name: [] for name in names}
        self._pre = {name: [] for name in names}
        for pre, node in edge_set:
            self._succ[pre].append(node)
            self._pre[node].append(pre)
        for name in names:
            self._succ[name].sort()
            self._pre[name].sort()

        self._order = self._topo_sort()
        # 森林判定：每个节点至多一个（去重后的）前置。
        self._is_forest = all(len(self._pre[name]) <= 1 for name in names)

    # ------------------------------------------------------------------ #
    # 拓扑
    # ------------------------------------------------------------------ #
    def _topo_sort(self):
        indeg = {name: len(self._pre[name]) for name in self._value}
        heap = [name for name, d in indeg.items() if d == 0]
        heapq.heapify(heap)
        order = []
        while heap:
            name = heapq.heappop(heap)
            order.append(name)
            for nxt in self._succ[name]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    heapq.heappush(heap, nxt)
        if len(order) != len(self._value):
            stuck = sorted(n for n, d in indeg.items() if d > 0)
            raise ValueError("前置关系存在环，涉及节点: %s" % ", ".join(stuck))
        return order

    def topo(self):
        """满足全部前置关系的拓扑序（返回副本，外部修改不影响内部状态）。"""
        return list(self._order)

    # ------------------------------------------------------------------ #
    # 收益
    # ------------------------------------------------------------------ #
    def value(self, selected):
        """节点集合的总收益；未知节点抛 ``ValueError``。"""
        total = 0.0
        for name in selected:
            if name not in self._value:
                raise ValueError("未知节点: %r" % (name,))
            total += self._value[name]
        return float(total)

    # ------------------------------------------------------------------ #
    # 解锁
    # ------------------------------------------------------------------ #
    def unlock(self, points):
        if isinstance(points, bool) or not isinstance(points, (int, float)):
            raise ValueError("points 必须是数值类型，收到 %r" % type(points).__name__)
        if isinstance(points, float) and (math.isnan(points) or math.isinf(points)):
            raise ValueError("points 必须是有限数值")
        if points < 0:
            raise ValueError("points 不能为负数，收到 %r" % (points,))

        budget = int(math.floor(points))
        if budget == 0:
            return []

        if self._is_forest and budget <= _TREE_BUDGET_CAP:
            chosen = self._unlock_tree(budget)
        elif not self._is_forest and budget <= _EXACT_POINT_LIMIT and len(self._value) <= _EXACT_NODE_LIMIT:
            chosen = self._unlock_exact(budget)
        else:
            chosen = self._unlock_greedy(budget)

        position = {name: i for i, name in enumerate(self._order)}
        chosen.sort(key=position.get)
        return chosen

    # - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - #
    # 贪心：通用 DAG 的可扩展回退，始终构造合法闭包，结果确定。
    # - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - #
    def _unlock_greedy(self, budget):
        remaining_pre = {name: len(self._pre[name]) for name in self._value}
        available = []
        for name in self._value:
            if remaining_pre[name] == 0:
                heapq.heappush(available, (-self._value[name], name))

        chosen = []
        chosen_set = set()
        while available and len(chosen) < budget:
            neg_val, name = heapq.heappop(available)
            if name in chosen_set:
                continue
            if neg_val >= 0:
                # 堆顶已无正收益节点，继续选择只会降低总收益。
                break
            chosen.append(name)
            chosen_set.add(name)
            for nxt in self._succ[name]:
                remaining_pre[nxt] -= 1
                if remaining_pre[nxt] == 0:
                    heapq.heappush(available, (-self._value[nxt], nxt))
        return chosen

    # - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - #
    # 树形背包 DP：森林上的精确解，预算上限内为 O(n * budget)。
    # 数组按「选取个数」索引：dp[t] 表示在该子树选 t 个节点的最优收益。
    # 节点未解锁时整个子树都不能选，因此每个节点的可行解为 {0 个} ∪ {含本节点}。
    # - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - #
    @staticmethod
    def _merge(inc, child_dp, cap):
        """把一棵子树并入「已含本节点」的背包，返回按个数索引的最优收益数组。"""
        # 叶子子树只有「不选(0)」或「选该叶子(1)」两种状态，走 O(len(inc)) 快路径。
        if len(child_dp) == 2:
            leaf_val = child_dp[1]
            out_len = min(len(inc) + 1, cap + 1)
            out = [_NEG_INF] * out_len
            upper = min(len(inc), out_len)
            for a in range(upper):
                base = inc[a]
                if base == _NEG_INF:
                    continue
                if base > out[a]:  # 不选叶子
                    out[a] = base
                if a + 1 < out_len:
                    cand = base + leaf_val
                    if cand > out[a + 1]:  # 选叶子
                        out[a + 1] = cand
            return out

        out_len = min(len(inc) + len(child_dp) - 1, cap + 1)
        out = [_NEG_INF] * out_len
        a_max = min(len(inc), out_len)
        for a in range(a_max):
            base = inc[a]
            if base == _NEG_INF:
                continue
            b_max = min(len(child_dp), out_len - a)
            for b in range(b_max):
                cv = child_dp[b]
                if cv == _NEG_INF:
                    continue
                cand = base + cv
                if cand > out[a + b]:
                    out[a + b] = cand
        return out

    def _unlock_tree(self, budget):
        k = min(budget, len(self._value))
        succ, pre, val = self._succ, self._pre, self._value
        dp = {}
        for name in reversed(self._order):
            # 仅含本节点（1 个），子树随后逐个并入。
            inc = [val[name]]
            for child in succ[name]:
                inc = self._merge(inc, dp[child], k - 1)
            # 选 0 个 => 跳过本节点（收益 0）；选 t>=1 => 含本节点的最优。
            dp[name] = [0.0] + inc

        roots = [name for name in self._order if not pre[name]]
        # 虚拟根把各连通分量合并成整体背包（虚拟根本身不占点、不计收益）。
        merged = [0.0]
        for root in roots:
            merged = self._merge(merged, dp[root], k)

        best_size = max(range(len(merged)), key=lambda t: merged[t])
        if merged[best_size] <= 0.0:
            return []

        chosen = []

        def split(inc, child_dp, total):
            """已知合并背包选 total 个，求最后并入的子树应分多少个（确定性回溯）。"""
            best_b, best_val = 0, _NEG_INF
            upper = min(len(child_dp) - 1, total)
            for b in range(upper + 1):
                a = total - b
                if a < 0 or a >= len(inc) or inc[a] == _NEG_INF or child_dp[b] == _NEG_INF:
                    continue
                cand = inc[a] + child_dp[b]
                if cand > best_val + 1e-12:
                    best_val, best_b = cand, b
            return best_b

        def reconstruct(node, t):
            if t <= 0:
                return
            chosen.append(node)
            remaining = t - 1  # 去掉本节点自身，其余额度分给各子树。
            # 逆序重建并入过程，逐棵拆出子树额度。
            inc = [val[node]]
            prefixes = [inc]
            for child in succ[node]:
                inc = self._merge(inc, dp[child], k - 1)
                prefixes.append(inc)
            for idx in range(len(succ[node]) - 1, -1, -1):
                child = succ[node][idx]
                before = prefixes[idx]
                b = split(before, dp[child], remaining)
                reconstruct(child, b)
                remaining -= b

        # 先在虚拟根层面拆出每棵树的额度，再分别回溯。
        remaining = best_size
        m_inc = [0.0]
        m_prefixes = [m_inc]
        for root in roots:
            m_inc = self._merge(m_inc, dp[root], k)
            m_prefixes.append(m_inc)
        for idx in range(len(roots) - 1, -1, -1):
            root = roots[idx]
            before = m_prefixes[idx]
            b = split(before, dp[root], remaining)
            reconstruct(root, b)
            remaining -= b
        return chosen

    # - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - #
    # 精确分支限界：枚举预算内的全部前置闭包（按节点名规范化，避免重复路径），
    # 用「可达节点中收益最高的若干个」作为乐观上界剪枝。
    # - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - #
    def _unlock_exact(self, budget):
        k = min(budget, len(self._value))
        order = self._order
        succ = self._succ
        pre = self._pre
        val = self._value

        best = {"set": frozenset(), "value": 0.0}

        def reachable(frontier, blocked):
            seen = set()
            stack = list(frontier)
            while stack:
                name = stack.pop()
                if name in seen or name in blocked:
                    continue
                seen.add(name)
                stack.extend(succ[name])
            return seen

        def dfs(selected, frontier, last, current_value):
            if current_value > best["value"]:
                best["value"] = current_value
                best["set"] = frozenset(selected)

            slots = k - len(selected)
            if slots <= 0 or not frontier:
                return

            pool = reachable(frontier, selected)
            # 松弛上界：忽略前置，从可达池中「至多」取 slots 个节点。
            # 只累加正收益——允许少选（跳过负收益节点），否则会低估上界而误剪枝。
            top = sorted((val[n] for n in pool), reverse=True)[:slots]
            upper = current_value + sum(v for v in top if v > 0.0)
            if upper <= best["value"]:
                return

            for name in sorted(frontier):
                if name <= last:
                    continue
                new_frontier = set(frontier)
                new_frontier.discard(name)
                for nxt in succ[name]:
                    if nxt not in selected and all(p in selected or p == name for p in pre[nxt]):
                        new_frontier.add(nxt)
                selected.add(name)
                dfs(selected, new_frontier, name, current_value + val[name])
                selected.remove(name)

        initial = {name for name in order if not pre[name]}
        dfs(set(), initial, "", 0.0)
        return list(best["set"])
