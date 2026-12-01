# 展品开发规范

在 `backend/app/algorithms` 增加模块并导出 `EXHIBITS` 列表。每个展品定义唯一 ID、所属展馆、名称、标签、难度、实验参数、预设、运行函数以及可选的比较配置。运行函数接受 `(params, ctx)`，通过 `ctx.rng` 取得独立随机源，调用 `ctx.emit(phase, explanation, state, metrics)` 记录快照，再返回最终指标和结果字典。长循环定期调用 `ctx.check()`。

`state.views` 使用带 `kind` 与 `title` 的 JSON 图块。标准画布支持 bars、matrix、scatter、line、grid、tree、tokens、table 和 flow。展品可组合这些图块。通过同一帧的 state 字段暴露关键中间变量。只有需要该信息才能理解计算时才记录完整矩阵或序列。

添加同 ID 的 Markdown 知识内容，包含问题、前置知识、机制、复杂度、情景、误区和可信资料。行间公式使用美元符号。源码由后端实际执行文件提供。在 `backend/tests` 验证关键结果、边界输入与适用算法的不变量。通过真实 UI 操作验证参数、图形、回放与错误提示。

## 画布字段

- `bars`：`values:number[]`，可选 `labels:string[]`、`active:number[]`、`done:number[]`。
- `matrix`：`values:(number|string|null)[][]`，可选 `rows:string[]`、`columns:string[]`、`active:[row,column][]`、`selectable:boolean`、`scale:"probability"|"diverging"`。
- `line`：`series:{name,points:[x,y][]}[]`，可选 `xLabel`、`yLabel`、`contours:{path:[x,y][]}[]`。
- `scatter`：`points:{x,y,group?,label?,shape?}[]`，可选 `lines:{name,points:[x,y][]}[]`、`regions:{x,y,width,height,group}[]`、`domain:[xmin,xmax,ymin,ymax]`。
- `grid`：`cells:string[][]`，可选 `weights:number[][]`。单元类型为 empty、wall、start、goal、frontier、visited、active、path。
- `tree`：`nodes:{id,label,detail?,active?}[]`、`edges:{from,to,label?}[]`。同一格式可用于拓扑，支持节点指定 `level`。
- `tokens`：`items:{text,id?,active?}[]`。
- `table`：`columns:string[]`、`rows:(number|string|null)[][]`，可选 `active:number`。
- `flow`：`items:{label,detail?,active?}[]`。

最终结果字典建议提供 `metrics` 字段作为对比表数据。字段名用户可见，状态和指标可以保留算法技术标识。

- `text`：`text:string`，用于可复制的多行输出，例如 RAG 的 Prompt。
- `scatter` 可设置 `equalAspect:true`，以相同比例绘制 X、Y 轴。
