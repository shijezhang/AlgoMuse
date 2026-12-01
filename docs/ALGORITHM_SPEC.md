# 展品开发规范

在 `backend/app/algorithms` 增加模块并导出 `EXHIBITS` 列表。每个展品定义唯一 ID、所属展馆、名称、标签、难度、实验参数、预设、运行函数以及可选的比较配置（主键 `compare_key` 和其他候选 `compare_options`）。运行函数接受 `(params, ctx)`，通过 `ctx.rng` 取得独立随机源，调用 `ctx.emit(phase, explanation, state, metrics)` 记录快照，再返回最终指标和结果字典。长循环定期调用 `ctx.check()`。只有已发生的计算步骤才可发出关键事件。共用辅助函数发射时可指定 `caller_depth` 将源码指到实际阶段。

`state.views` 使用带 `kind` 与 `title` 的 JSON 图块。标准画布支持 bars、matrix、scatter、line、grid、tree、tokens、table 和 flow。展品可组合这些图块。通过同一帧的 state 字段暴露关键中间变量。只有需要该信息才能理解计算时才记录完整矩阵或序列。

添加同 ID 的 Markdown 知识内容，包含问题、前置知识、机制、复杂度、情景、误区和可信资料。行间公式使用美元符号。源码由后端实际执行文件提供。在 `backend/tests` 验证关键结果、边界输入与适用算法的不变量。通过真实 UI 操作验证参数、图形、回放与错误提示。

## 画布字段

- `bars`：`values:number[]`，可选 `labels:string[]`、`active:number[]`、`done:number[]`。
- `matrix`：`values:(number|string|null)[][]`，可选 `rows:string[]`、`columns:string[]`、`active:[row,column][]`、`selectable:boolean`、`scale:"probability"|"diverging"`、`masked:boolean[][]`、`rowLabel` 和 `columnLabel`。
- `line`：`series:{name,points:[x,y][]}[]`，可选 `xLabel`、`yLabel`、`contours:{path:[x,y][]}[]`。
- `scatter`：`points:{x,y,group?,label?,shape?}[]`，可选 `lines:{name,points:[x,y][]}[]`、`regions:{x,y,width,height,group}[]`、`domain:[xmin,xmax,ymin,ymax]`。
- `grid`：`cells:string[][]`，可选 `weights:number[][]`。单元类型为 empty、wall、start、goal、frontier、visited、active、path。
- `tree`：`nodes:{id,label,detail?,active?}[]`、`edges:{from,to,label?}[]`。同一格式可用于拓扑，支持节点指定 `level`。
- `tokens`：`items:{text,id?,active?}[]`。
- `table`：`columns:string[]`、`rows:(number|string|null)[][]`，可选 `active:number`。
- `flow`：`items:{label,detail?,active?}[]`。

最终结果字典建议提供 `metrics` 字段作为对比表数据。字段名用户可见，状态和指标可以保留算法技术标识。

- `text`：`text:string`，用于可复制的多行输出，例如 RAG 的 Prompt。
- `scatter` 可设置 `equalAspect:true`，以相同比例绘制 X、Y 轴。规则分类网格可用 `regionGrid:{origin:[x,y],step:[dx,dy],groups:number[][]}`，每行对应递增 Y。散点折线支持 `group` 与 `dash`，图块可设置 `legend:true`。

## 新增展品步骤

1. 创建 `backend/app/algorithms/example.py`，从 `app.core` 使用 `Exhibit`、`Param`、`Trace` 和 `view`。定义计算函数及 `EXHIBITS = [Exhibit(...)]`，重启 API 后由注册表自动发现。版本更新时在 `learning.py` 中维护该展品的关联与学习位置。
2. 需要固定的学习顺序时，将新 ID 加入 `registry.py` 对应展馆的 `roadmap`。未显式排序的展品会自动出现在展馆后部。
3. 将 `content/exhibits/example.md` 与 Python 模块对应。知识区使用同一个 ID 读取 Markdown，可用 LaTeX 和相对仓库外的公开参考链接。
4. 在 `backend/tests` 添加能独立校验核心计算的测试。通用契约测试会自动运行新展品的默认参数与预设。浏览器验收应把新 ID 加入 `frontend/tests/exhibits.spec.ts`。
5. 运行 `scripts/test`。源代码联动指向发射事件的位置，图块必须可由当前事件复现。高频循环应调用 `Trace.check()`，按实际需要保留中间量。
