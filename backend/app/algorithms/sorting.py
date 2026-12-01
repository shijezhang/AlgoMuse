"""五种排序算法及真实比较、交换和写入轨迹。"""

from ..core import Exhibit, InputError, Param, Trace, numbers, view


METHODS = {
    "bubble": "冒泡排序",
    "insertion": "插入排序",
    "merge": "归并排序",
    "quick": "快速排序",
    "heap": "堆排序",
}
COMPLEXITY = {
    "bubble": ("O(n)", "O(n²)", "O(n²)", "O(1)", "稳定"),
    "insertion": ("O(n)", "O(n²)", "O(n²)", "O(1)", "稳定"),
    "merge": ("O(n log n)", "O(n log n)", "O(n log n)", "O(n)", "稳定"),
    "quick": ("O(n log n)", "O(n log n)", "O(n²)", "最坏 O(n)", "不稳定"),
    "heap": ("O(n)", "O(n log n)", "O(n log n)", "O(1)", "不稳定"),
}


class SortSteps:
    def __init__(self, values: list[int], trace: Trace):
        self.values = values.copy()
        self.trace = trace
        self.counts = {"比较次数": 0, "交换次数": 0, "主数组写入": 0, "辅助缓冲写入": 0}

    def show(self, phase, explanation, indices=(), *, event_type="state", **detail):
        done = range(len(self.values)) if phase == "已排序" else detail.get("done", [])
        self.trace.emit(phase, explanation, {
            "values": self.values,
            **detail,
            "views": [view("bars", "当前数组", values=self.values, active=list(indices), done=list(done))],
        }, self.counts, event_type=event_type, caller_depth=2)

    def compare(self, left, right, indices, **detail):
        self.counts["比较次数"] += 1
        self.show("比较", f"比较 {left} 与 {right}。", indices, compared=[left, right], **detail)
        return (left > right) - (left < right)

    def swap(self, i, j, **detail):
        if i == j:
            return
        self.values[i], self.values[j] = self.values[j], self.values[i]
        self.counts["交换次数"] += 1
        self.counts["主数组写入"] += 2
        self.show("交换", f"交换索引 {i} 与 {j} 上的值。", (i, j), **detail)

    def write(self, index, value, **detail):
        self.values[index] = value
        self.counts["主数组写入"] += 1
        self.show("写入", f"将 {value} 写入索引 {index}。", (index,), **detail)


def bubble(steps):
    values = steps.values
    for end in range(len(values) - 1, 0, -1):
        changed = False
        for i in range(end):
            j = i + 1
            if steps.compare(values[i], values[j], (i, j)) > 0:
                steps.swap(i, j)
                changed = True
        steps.show("有序后缀", f"索引 {end} 起的后缀已排序。", done=list(range(end, len(values))), event_type="sort_pass")
        if not changed:
            break


def insertion(steps):
    values = steps.values
    for i in range(1, len(values)):
        key = values[i]
        j = i
        steps.show("取出待插入项", f"暂存 {key}，查找它在有序前缀中的位置。", (i,), key=key)
        while j > 0 and steps.compare(values[j - 1], key, (j - 1, j), key=key) > 0:
            steps.write(j, values[j - 1], key=key)
            j -= 1
        if j != i:
            steps.write(j, key)
        steps.show("有序前缀", f"索引 0 至 {i} 已排序。", done=list(range(i + 1)), event_type="sort_pass")


def merge(steps):
    values = steps.values

    def sort(start, end):
        if end - start < 2:
            return
        mid = (start + end) // 2
        sort(start, mid)
        sort(mid, end)
        left, right = values[start:mid], values[mid:end]
        steps.counts["辅助缓冲写入"] += len(left) + len(right)
        steps.show("归并准备", f"归并两个有序区间 [{start}, {mid})、[{mid}, {end})。", (start, mid), left=left, right=right)
        i = j = 0
        for target in range(start, end):
            # 相等时优先从左半边取值，保留原始相对顺序。
            if j == len(right) or (i < len(left) and steps.compare(
                left[i], right[j], (start + i, mid + j), left_buffer=left, right_buffer=right,
            ) <= 0):
                value = left[i]
                i += 1
            else:
                value = right[j]
                j += 1
            steps.write(target, value, left_remaining=left[i:], right_remaining=right[j:])
        steps.show("归并完成", f"区间 [{start}, {end}) 已合并为有序区间。",
                   event_type="sort_pass", interval=[start, end])

    sort(0, len(values))


def quick(steps):
    values = steps.values

    def sort(lo, hi):
        if lo >= hi:
            return
        pivot = values[hi]
        boundary = lo
        steps.show("分区", f"选用右端元素 {pivot} 作为 pivot。", (hi,), pivot=pivot, interval=[lo, hi])
        for i in range(lo, hi):
            if steps.compare(values[i], pivot, (i, hi), pivot=pivot) < 0:
                steps.swap(i, boundary, pivot=pivot)
                boundary += 1
        steps.swap(boundary, hi, pivot=pivot)
        steps.show("分区完成", f"基准落在索引 {boundary}，继续递归处理两侧。", (boundary,), pivot=pivot, interval=[lo, hi], pivot_index=boundary, event_type="partition")
        sort(lo, boundary - 1)
        sort(boundary + 1, hi)

    sort(0, len(values) - 1)


def heap(steps):
    values = steps.values

    def sift_down(root, size):
        while 2 * root + 1 < size:
            child = 2 * root + 1
            if child + 1 < size and steps.compare(values[child], values[child + 1], (child, child + 1), heap_size=size) < 0:
                child += 1
            if steps.compare(values[root], values[child], (root, child), heap_size=size) >= 0:
                return
            steps.swap(root, child, heap_size=size)
            root = child

    for root in range(len(values) // 2 - 1, -1, -1):
        sift_down(root, len(values))
    steps.show("建堆完成", "每个父节点的值大于或等于它的子节点。", (0,), heap_size=len(values), event_type="sort_pass")
    for end in range(len(values) - 1, 0, -1):
        steps.swap(0, end, heap_size=end, done=list(range(end, len(values))))
        sift_down(0, end)


def run(params, trace):
    method = params["method"]
    shape = params["shape"]
    n = params["size"]
    if shape == "custom":
        sequence = numbers(params["values"], 32, integer=True, bound=999)
        if len(sequence) < 2:
            raise InputError("排序实验至少需要两个元素。")
    elif shape == "random":
        sequence = trace.rng.integers(6, 97, size=n).tolist()
    else:
        sequence = [(i + 1) * 3 for i in range(n)]
        if shape == "reverse":
            sequence.reverse()
        else:
            i = int(trace.rng.integers(0, n - 1))
            sequence[i], sequence[i + 1] = sequence[i + 1], sequence[i]

    steps = SortSteps(sequence, trace)
    steps.show("初始化", f"将同一份初始数组交给{METHODS[method]}。")
    implementations = {"bubble": bubble, "insertion": insertion, "merge": merge, "quick": quick, "heap": heap}
    implementations[method](steps)
    best, average, worst, space, stability = COMPLEXITY[method]
    steps.show("已排序", "排序结束，可回放比较与写入操作。", event_type="complete")
    metrics = {
        **steps.counts,
        "步骤数": len(trace.events),
        "理论最好时间": best,
        "理论平均时间": average,
        "理论最坏时间": worst,
        "理论额外空间": space,
        "稳定性": stability,
    }
    return {"initial": sequence, "values": steps.values, "method": method, "metrics": metrics}


EXHIBITS = [Exhibit(
    "sorting", "classical", "排序算法对比", "Sorting Algorithms",
    "跟随比较、交换与归并操作，在同一组输入上观察五种排序策略的不同代价。",
    "入门", ["排序", "分治", "堆", "稳定性"], [
        Param("method", "排序算法", "select", "quick", "选择要执行的算法。", options=METHODS),
        Param("shape", "输入分布", "select", "custom", "自定义时使用下方数组。", options={
            "custom": "自定义数组", "random": "随机数组", "reverse": "逆序数组", "near": "近乎有序数组",
        }),
        Param("size", "生成元素数量", "integer", 12, "对随机、逆序和近乎有序数组生效。", 2, 32, 1),
        Param("values", "自定义数组", "text", "21, 71, 43, 89, 32, 56, 15, 66, 36, 96, 50, 76",
              "选择自定义分布时读取。输入 2–32 个整数，以逗号或空格分隔。"),
    ], run, {
        "比较逆序输入": {"shape": "reverse", "method": "bubble"},
        "观察稳定归并": {"shape": "custom", "values": "7, 3, 7, 3, 2, 8, 4", "method": "merge"},
        "近乎有序": {"shape": "near", "method": "insertion"},
    }, "method", "bars",
)]
