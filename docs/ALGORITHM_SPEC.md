# 展品开发规范

在 `backend/app/algorithms` 增加公开展品模块并导出 `EXHIBITS` 列表。共享计算模块用 `_` 开头，展品之间通过这些计算模块复用公式。每个展品定义唯一 ID、所属展馆、名称、标签、难度、实验参数、预设、运行函数以及可选的比较配置。运行函数接受 `(params, ctx)`，通过 `ctx.rng` 取得独立随机源，调用 `ctx.emit(phase, explanation, state, metrics)` 记录快照，再返回最终指标和结果字典。长循环定期调用 `ctx.check()`。

`state.views` 使用带 `kind` 与 `title` 的 JSON 图块。展品可组合图块。通过同一帧的 state 字段暴露关键中间变量。只有需要该信息才能理解计算时才记录完整矩阵或序列。

添加同 ID 的 Markdown 知识内容，包含问题、前置知识、机制、复杂度、情景、误区和可信资料。行间公式使用美元符号。源码由后端实际执行文件提供。在 `backend/tests` 验证关键结果、边界输入与适用算法的不变量。通过真实 UI 操作验证参数、图形、回放与错误提示。

## 画布协议

图块字段与种类由后端定义，前端使用从 OpenAPI 派生的类型。添加或修改图块后运行 `./scripts/api-types`。默认运行与预设的轨迹会自动校验图块结构及序列化前后的数据。 [画布 Schema](../backend/app/view_schema.py)

- `matrix` 的 `active` 坐标采用 `[row, column]`，`line` 与 `scatter` 的数据坐标采用 `[x, y]`。`scatter` 的 `domain` 顺序为 `[xmin, xmax, ymin, ymax]`，`equalAspect` 使用相同的横纵坐标比例。
- `grid` 使用 `empty`、`wall`、`start`、`goal`、`frontier`、`visited`、`active` 和 `path`，缺省权重可用 `null`。`tree` 可呈现拓扑，提供 `level` 时按指定层级排列。
- `text` 适合可复制的多行输出，例如 RAG 的 Prompt。最终结果的 `metrics` 用于对比表，其名称会展示给用户。

## 新增展品步骤

1. 创建 `backend/app/algorithms/example.py`，从 `app.core` 使用 `Exhibit`、`Param`、`Trace` 和 `view`。定义计算函数及 `EXHIBITS = [Exhibit(...)]`，重启 API 后由注册表自动发现。
2. 需要固定的学习顺序时，将新 ID 加入 `registry.py` 对应展馆的 `roadmap`。未显式排序的展品会自动出现在展馆后部。
3. 将 `content/exhibits/example.md` 与 Python 模块对应。知识区使用同一个 ID 读取 Markdown，可用 LaTeX 和相对仓库外的公开参考链接。
4. 在 `backend/tests` 添加能独立校验核心计算的测试。通用契约测试会自动运行新展品的默认参数与预设。Playwright 依据内容文件自动发现每个展品，后端测试检查内容和注册 ID 一一对应。
5. 运行 `scripts/test`。源代码联动指向发射事件的位置，图块必须可由当前事件复现。高频循环应调用 `Trace.check()`，按实际需要保留中间量。
