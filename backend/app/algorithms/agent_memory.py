"""Deterministic, rule-based short- and long-term memory."""

import re
from dataclasses import dataclass, asdict

from ..core import Exhibit, InputError, Param, view

DEFAULT = """对话|签到|2|0|用户询问展馆开放时间
事实|开放时间|5|0|开放时间是早上九点
任务|路线|4|0|上次已完成机器学习展馆路线
对话|提醒|2|2|临时提醒晚上还有讲座
事实|开放时间|5|0|开放时间是早上十点
事实|开放时间|5|0|开放时间是早上十点
任务|预约|3|0|已登记大语言模型展馆讲座"""
KINDS = {"对话", "事实", "任务"}
STRATEGIES = {"balanced": "综合评分", "recent": "时间优先", "relevant": "相关性优先", "important": "重要性优先"}
TOKEN = re.compile(r"[a-z0-9_]+|[^\W\d_]", re.I)


def tokens(text):
    return TOKEN.findall(text.casefold())


@dataclass(frozen=True)
class Entry:
    kind: str
    key: str
    text: str
    importance: int
    tick: int
    ttl: int

    @property
    def identity(self):
        return self.kind, self.key.casefold()

    @property
    def formatted(self):
        return f"{self.kind} {self.key}: {self.text}"


def parse_events(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not 1 <= len(lines) <= 24:
        raise InputError("请输入 1–24 行记忆事件。")
    events = []
    for tick, line in enumerate(lines, 1):
        kind, key, importance, ttl, body = (list(map(str.strip, line.split("|", 4))) + [""] * 5)[:5]
        if (kind not in KINDS or not 1 <= len(key) <= 24 or not 1 <= len(body) <= 200
                or importance not in {"1", "2", "3", "4", "5"} or not ttl.isascii() or not ttl.isdigit() or len(ttl) > 2 or int(ttl) > 30):
            raise InputError(f"第 {tick} 行需要 类型|键|重要性(1–5)|有效步数(0–30)|内容。")
        events.append(Entry(kind, key, body, int(importance), tick, int(ttl)))
    return events


def expire(entries, now):
    removed = []
    for key, entry in list(entries.items()):
        if entry.ttl and now >= entry.tick + entry.ttl:
            removed.append(entries.pop(key))
    return removed


def rank(entries, query, now, strategy):
    terms = set(tokens(query))
    scored = []
    for entry in entries:
        relevance = len(terms & set(tokens(entry.formatted))) / max(1, len(terms))
        recent = 1 / (now-entry.tick+1)
        importance = entry.importance/5
        score = {"recent": recent, "relevant": relevance, "important": importance,
                 "balanced": .6*relevance + .25*importance + .15*recent}[strategy]
        scored.append((entry, score, relevance, recent))
    return sorted(scored, key=lambda item: (-item[1], -item[0].tick))


def run(params, trace):
    events = parse_events(params["events"])
    short, long = {}, {}
    audit = []

    def memory_view(title, entries):
        return view("table", title, columns=["类型", "键", "内容", "重要性", "写入时刻", "过期时刻"], rows=[
            [e.kind, e.key, e.text, e.importance, e.tick, e.tick+e.ttl if e.ttl else None] for e in entries.values()
        ])

    trace.emit("初始化记忆", "短期区保留最近输入。长期区按同类型与键合并记录，并按容量淘汰。", {
        "views": [memory_view("短期记忆", short), memory_view("长期记忆", long)],
    }, {"短期条数": 0, "长期条数": 0})

    def record(now, operation, entry, detail):
        audit.append(dict(tick=now, operation=operation, key=entry.key, kind=entry.kind, text=entry.text))
        trace.emit(operation, detail, {"operation": audit[-1], "views": [
            memory_view("长期记忆", long), memory_view("短期记忆", short),
            view("table", "写入与淘汰日志", columns=["时刻", "动作", "键"],
                 rows=[[item["tick"], item["operation"], item["key"]] for item in audit]),
        ]}, {"短期条数": len(short), "长期条数": len(long)}, event_type="memory_event", caller_depth=2)

    def remove_expired(now):
        for entry in expire(short, now):
            record(now, "短期过期", entry, f"「{entry.key}」到达有效步数，从短期记忆移除。")
        for entry in expire(long, now):
            record(now, "长期过期", entry, f"「{entry.key}」到达有效步数，从长期记忆移除。")

    for entry in events:
        remove_expired(entry.tick)
        key = entry.identity
        prior = long.get(key)
        short.pop(key, None)
        short[key] = entry
        if len(short) > params["short_capacity"]:
            old = short.pop(next(iter(short)))
            record(entry.tick, "短期淘汰", old, f"最近窗口已满，移除最早的「{old.key}」。")
        long[key] = entry
        if prior is None:
            record(entry.tick, "写入", entry, f"新增「{entry.key}」。")
        elif " ".join(prior.text.casefold().split()) == " ".join(entry.text.casefold().split()):
            record(entry.tick, "重复合并", entry, f"「{entry.key}」内容重复，刷新写入时刻、有效期和重要性。")
        else:
            record(entry.tick, "冲突更新", entry, f"「{entry.key}」与旧内容冲突，由最近写入替换。旧内容为「{prior.text}」。")
        if len(long) > params["capacity"]:
            weakest = min(long.values(), key=lambda item: (item.importance, item.tick))
            del long[weakest.identity]
            record(entry.tick, "长期淘汰", weakest, f"容量已满：移除重要性最低的「{weakest.key}」，同分时移除最早记录。")

    now = len(events) + params["query_delay"]
    remove_expired(now)
    ranked = rank(long.values(), params["query"], now, params["strategy"])
    trace.emit("检索长期记忆", "相关性使用查询词项覆盖率；时间用逻辑步数计算。评分并列时选择更新的条目。", {
        "views": [view("table", "长期检索排名", columns=["键", "分数", "相关性", "时间分", "重要性"], rows=[
            [e.key, score, rel, recent, e.importance] for e,score,rel,recent in ranked
        ]), memory_view("短期记忆", short)],
    }, {"长期候选条数": len(ranked), "查询时刻": now}, event_type="retrieval")

    included = []
    added = set()
    remaining = params["budget"]
    decisions = []
    candidates = [(entry, "短期") for entry in reversed(short.values())]
    candidates += [(entry, "长期") for entry, *_ in ranked[:params["top_k"]]]
    for entry, source in candidates:
        cost = len(tokens(entry.formatted))
        if entry.identity in added:
            reason = "已在上下文中"
        elif cost > remaining:
            reason = "预算不足"
        else:
            reason = "已纳入"
            remaining -= cost
            included.append({"source": source, "cost": cost, **asdict(entry)})
            added.add(entry.identity)
        decisions.append([entry.key, source, cost, reason])

    context = "\n".join(f"{item['kind']} {item['key']}: {item['text']}" for item in included)
    metrics = {"加入条目": len(added), "上下文词项": params["budget"]-remaining, "剩余词项预算": remaining,
               "长期记忆条数": len(long), "短期记忆条数": len(short)}
    trace.emit("构建上下文", "先纳入最近短期记录，再扫描长期 Top-K。重复键跳过，超预算整条跳过。预算使用本地词项计数。", {
        "views": [view("text", "生成的上下文", text=context or "（预算内没有可选记录）"),
                  view("table", "候选纳入结果", columns=["键", "来源", "词项成本", "处理"], rows=decisions)],
    }, metrics, event_type="complete")
    return {"short": [asdict(e) for e in short.values()], "long": [asdict(e) for e in long.values()],
            "ranked": [asdict(e) for e, *_ in ranked], "audit": audit, "included": included,
            "context": context, "metrics": metrics}


EXHIBITS = [Exhibit(
    "agent-memory", "agent", "Agent 记忆", "Agent Memory",
    "编辑对话、事实和任务，观察本地规则如何更新、检索并组装上下文。", "进阶",
    ["Short-term Memory", "Long-term Memory", "Context Window", "TTL", "记忆检索"],
    [
        Param("events", "记忆事件", "textarea", DEFAULT, "每行：类型|键|重要性|有效步数|内容。类型为对话、事实或任务，0 表示永不过期。"),
        Param("query", "检索查询", "text", "展馆开放时间", "匹配键和内容。中文按单字、ASCII 按词。"),
        Param("strategy", "检索策略", "select", "balanced", "综合分为 0.6×相关性 + 0.25×重要性 + 0.15×时间分。", options=STRATEGIES),
        Param("short_capacity", "短期记忆容量", "integer", 2, "按键保留最近写入的记录数。", 0, 12),
        Param("capacity", "长期记忆容量", "integer", 5, "保留条数达到上限时按重要性、时间淘汰。", 1, 24),
        Param("top_k", "Top-K", "integer", 3, "检索的长期候选条数。", 1, 24),
        Param("budget", "Context Window Budget", "integer", 48, "上下文最多可容纳的本地词项数。", 0, 512),
        Param("query_delay", "末次写入后等待步数", "integer", 0, "用于观察查询时的有效期淘汰。", 0, 30),
    ], run, {"偏重相关性": {"strategy": "relevant", "short_capacity": 0}, "小容量": {"capacity": 2, "budget": 26}},
    compare_key="strategy", compare_options=('budget', 'capacity', 'top_k', 'short_capacity'), preview="text",
)]
