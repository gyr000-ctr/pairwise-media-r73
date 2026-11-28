"""craftqueue 核心 API（仅使用 Python 标准库）。

模型：单工作台、非抢占式优先级制作队列。

- 同一时刻只有队首作业在制作，其余作业在等待堆中按 ``(priority, seq)``
  排序；priority 数值越小越优先，同优先级严格按加入序（稳定）。
- 作业完成时刻按累计工时解析计算，tick 推进时用 1e-9 容差判定边界，
  避免小数 tick 累加产生的浮点漂移导致该完成的作业未完成。
- 取消等待中的作业（进度 0）全额返还；取消制作中的作业按
  ``consumed = cost * progress``、``refund = cost - consumed`` 计算，
  保证 consumed + refund == cost（仅 1 ulp 内误差）。
"""

import heapq
import math

# 完成判定容差：累计时间与解析式之差在 1e-9 内即视为到达完成时刻
EPS = 1e-9


def _is_number(value):
    """bool 不作为合法数值（True/False 语义上不是数量）。"""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class CraftQueue:
    def __init__(self, slots):
        # 非法容量可区分报错：类型错误 -> TypeError，取值错误 -> ValueError
        if not isinstance(slots, int) or isinstance(slots, bool):
            raise TypeError("slots 必须为 int")
        if slots <= 0:
            raise ValueError("slots 必须为正整数")
        self._slots = slots

        self._active = None          # 正在制作的作业
        self._heap = []              # 等待作业堆：(priority, seq, job)
        self._jobs = {}              # name -> job（含 active 与等待中）
        self._done = []              # 已完成作业名（按完成顺序）
        self._finish_times = {}      # name -> 解析完成时刻（仿真时间）
        self._refunds = {}           # name -> 取消返还总量
        self._size = 0               # 存活作业数（active + 等待）
        self._seq = 0                # 全局加入序号（稳定排序用）

        self._time = 0.0             # 仿真时间（dt 累计）
        self._cursor = 0.0           # 已完成作业的解析累计工时
        # 最近一次 空闲->忙碌 锚点：完成时刻 = anchor_sim + (clock - anchor_clock)
        self._anchor_sim = 0.0
        self._anchor_clock = 0.0

    # ------------------------------------------------------------------ 查询
    def size(self):
        """当前队列中的存活作业数（含制作中），恒为 int。"""
        return self._size

    def done(self):
        """所有已完成作业名（按完成顺序的拷贝）。"""
        return list(self._done)

    def refund(self, name):
        """取消后返还的材料总量（多材料取数量之和）；无记录返回 0。"""
        return self._refunds.get(name, 0)

    # ------------------------------------------------------------------ 入队
    def add(self, name, dur, cost, priority=0):
        """加入一个制作作业。

        容量满时返回 False 表示拒绝；输入非法抛出 ValueError/TypeError；
        重名抛出 ValueError。成功返回 True。
        priority 数值越小越优先，同优先级按加入序（稳定）。
        """
        if not _is_number(dur):
            raise TypeError("dur 必须为数值")
        if not math.isfinite(dur):
            raise ValueError("dur 必须为有限数")
        if dur <= 0:
            raise ValueError("dur 必须为正数")
        if not isinstance(cost, dict):
            raise TypeError("cost 必须为 dict")
        for material, amount in cost.items():
            if not _is_number(amount):
                raise TypeError("材料数量必须为数值")
            if amount < 0:
                raise ValueError("材料数量不能为负: %r" % (material,))
        if name in self._jobs:
            raise ValueError("重名作业: %r" % (name,))
        if self._size >= self._slots:
            return False

        job = {
            "name": name,
            "dur": float(dur),
            "cost": dict(cost),
            "elapsed": 0.0,
            "seq": self._seq,
            "priority": priority,
            "cancelled": False,
            "start_clock": self._cursor,
            "finish": None,
        }
        self._seq += 1
        self._jobs[name] = job
        self._size += 1

        if self._active is None:
            # 空闲 -> 忙碌：建立锚点
            self._anchor_sim = self._time
            self._anchor_clock = self._cursor
            self._active = job
        else:
            # 非抢占：当前作业不可打断，新作业按优先级进入等待堆
            heapq.heappush(self._heap, (priority, job["seq"], job))
        return True

    # ------------------------------------------------------------------ 推进
    def tick(self, dt):
        """推进仿真时间 dt，返回本次 tick 内完成的作业名列表（按完成顺序）。"""
        if not _is_number(dt):
            raise TypeError("dt 必须为数值")
        if not math.isfinite(dt):
            raise ValueError("dt 必须为有限数")
        if dt < 0:
            raise ValueError("dt 不能为负")

        self._time += float(dt)
        budget = float(dt)
        completed = []

        while self._active is not None and budget > 0.0:
            job = self._active
            need = job["dur"] - job["elapsed"]

            if need <= budget + EPS:
                # 作业在本 tick 内到达完成时刻（EPS 内容差视为边界到达）
                if budget >= need:
                    budget -= need
                else:
                    budget = 0.0
                job["elapsed"] = job["dur"]
                # 解析完成时刻：锚点仿真时间 + 累计工时差，不携带 dt 漂移
                finish = self._anchor_sim + (
                    job["start_clock"] + job["dur"] - self._anchor_clock
                )
                job["finish"] = finish
                name = job["name"]
                completed.append(name)
                self._done.append(name)
                self._finish_times[name] = finish
                del self._jobs[name]
                self._size -= 1
                self._cursor += job["dur"]
                self._active = self._pop_waiting()
            else:
                job["elapsed"] += budget
                budget = 0.0

        return completed

    def _pop_waiting(self):
        """弹出下一个存活的等待作业，跳过已取消的墓碑条目。"""
        while self._heap:
            _priority, _seq, job = heapq.heappop(self._heap)
            if not job["cancelled"]:
                job["start_clock"] = self._cursor
                return job
        return None

    # ------------------------------------------------------------------ 取消
    def cancel(self, name):
        """取消作业并按进度比例返还材料，返回返还总量。

        进度 p = elapsed / dur：
        消耗 consumed = cost * p，返还 refund = cost - consumed，
        两者之和恒等于原始 cost。等待中的作业 p=0，全额返还（保留 int）。
        """
        job = self._jobs.get(name)
        if job is None:
            raise ValueError("作业不存在: %r" % (name,))

        progress = job["elapsed"] / job["dur"]
        if progress < 0.0:
            progress = 0.0
        elif progress > 1.0:
            progress = 1.0

        cost = job["cost"]
        if progress == 0.0:
            # 未开工：原样全额返还，int 材料保持 int 类型
            details = dict(cost)
            refund_total = sum(cost.values())
        else:
            details = {}
            for material, amount in cost.items():
                consumed = amount * progress
                details[material] = amount - consumed
            refund_total = math.fsum(details.values()) if details else 0

        self._refunds[name] = refund_total
        self._jobs.pop(name)
        self._size -= 1

        if self._active is job:
            self._active = self._pop_waiting()
        else:
            # 懒删除：堆内条目标记为墓碑，弹出时跳过
            job["cancelled"] = True
        return refund_total
