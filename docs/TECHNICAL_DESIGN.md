# 技术设计

## 模块

- `backend/app/core.py` 定义展品、参数、可视化数据和 Trace 生成约定。算法模块导出 `EXHIBITS`，注册表从算法包自动载入。算法从受校验的配置和独立随机种子计算事件。
- FastAPI 由固定容量的线程池执行实验，工作线程按事件与计算检查点处理超时和取消。内存同时限制任务数量、单任务事件数与序列化体积。运行结束后由浏览器回放快照。
- React、TypeScript、Vite、React Router、TanStack Query 和 Zustand 负责页面、请求、播放和本地偏好。SVG 和 HTML 负责算法图表、网格、热力图、矩阵和执行流。KaTeX 渲染公式。
- 中文知识内容存放在 `content/exhibits`。源码从所有运行模块同一份 Python 文件读取，行号取自真实事件发射位置。
- 后端状态是计算真值。前端编辑网格和参数，按后端返回的数值绘图。回退和跳转直接读取历史快照。

## HTTP 协议

以 `/api` 为前缀。GET `/health`、`/catalog`、`/previews`、`/exhibits/{id}` 和 `/exhibits/{id}/knowledge` 提供健康、目录、缩略图、参数和知识。预览响应以展品 ID 为键、图块数组为值。POST `/exhibits/{id}/runs` 接收 `{params, seed}`。GET `/runs/{id}` 查询状态及完成结果，DELETE `/runs/{id}` 请求取消。POST `/exhibits/{id}/compare` 接收同种子的 2–3 组参数。已处理的 API 错误使用 `{error:{code,message}}`，任务内的异步错误位于状态响应的 `error` 字段。非法 Host 由入口中间件返回纯文本 400。具体状态码和响应结构由服务的 `/openapi.json` 提供。

Trace 包含 `schema_version`、`algorithm_id`、`run_id`、`seed`、`params`、`events`、`result` 和 `elapsed_ms`。每个事件含 `step`、`phase`、`event_type`、`state`、`metrics`、`explanation` 和 `code_reference`。`state.views` 与预览共用图块协议，`state` 和 `result` 保留展品的额外数据。展示计时使用后端本机单次测量，受到运行规模与环境影响。修改 HTTP 或画布 Schema 后运行 `./scripts/api-types` 更新客户端派生文件，`scripts/test` 检查同步。

## 参数与资源

由展品注册参数定义消费类型与默认值，执行函数负责跨字段校验与数据集限额。用户文本始终作为数据。API 只监听回环地址，本地 Vite 代理同源 API。Python 3.12 由 uv 管理依赖，npm 锁定 JavaScript 依赖。

## Tutor 扩展

后续 Tutor 可以接受已校验的展品 ID、知识内容、参数和当前 TraceEvent 并返回结构化解释。保持解释服务与执行入口分离，候选配置仍经现有 Schema 验证。

## 运行细节

- 默认最多 2 个工作线程、6 个排队与运行中的实验。内存保留最多 12 个记录，终态记录在后续提交时按 30 分钟回收。ASGI 启动时创建队列，退出时取消未完成的任务并等待工作线程退出。直接查询端点返回同一结构的运行状态及结果。
- 进程内测试使用 `with TestClient(app)` 启动完整 ASGI 生命周期。计算错误日志包含任务 ID 和展品 ID，客户端收到稳定错误码和用户提示。
- 设置、搜索和播放由浏览器处理。局部图像采样将选中的图像转换为参数矩阵，卷积全部在后端计算。Python 源码和 Markdown 均来自项目内已注册展品。
- 输入限制以请求体 300 KB、展品独立范围、每次运行 2,000 帧及 8 MB 为边界。任务信号由 `Trace.check()` 和事件发射处理。前端取消或离开展品时停止状态轮询并通知后端。测试验证排队与进行中两种取消。

## 技术决策

1. NumPy 加可读 Python 负责状态转移与解析梯度，数值差分和独立参考用于校验。这让全部实验走同一个本地 CPU 环境。
2. 以事件快照回放作为小规模实验默认协议。保留必要的中间量和可重放种子，训练和大图按明确规则抽样。
3. 使用统一运行组件和多种原生 SVG/HTML 视图。新增展品可组合已有图块，另有展品专用数据和参数；源代码和 LaTeX 只在实验路由加载。
4. 教学策略、模型及数据流程均在受校验的配置下执行。RAG 模板与规则 Agent 的边界随展品内容说明。
