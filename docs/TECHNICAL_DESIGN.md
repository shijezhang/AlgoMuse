# 技术设计

## 模块

- `backend/app/core.py` 定义展品、参数、可视化数据和 Trace 生成约定。算法模块导出 `EXHIBITS`，注册表从算法包自动载入。算法从受校验的配置和独立随机种子计算事件。
- FastAPI 由固定容量的线程池执行实验，工作线程按事件与计算检查点处理超时和取消。内存同时限制任务数量、单任务事件数与序列化体积。运行结束后由浏览器回放快照。
- React、TypeScript、Vite、React Router、TanStack Query 和 Zustand 负责页面、请求、播放和本地偏好。SVG 和 HTML 负责算法图表、网格、热力图、矩阵和执行流。KaTeX 渲染公式。
- 中文知识内容存放在 `content/exhibits`。源码从所有运行模块同一份 Python 文件读取，行号取自真实事件发射位置。
- 后端状态是计算真值。前端编辑网格和参数，按后端返回的数值绘图。回退和跳转直接读取历史快照。

## HTTP 协议

以 `/api` 为前缀。GET `/health`、`/catalog`、`/exhibits/{id}` 和 `/exhibits/{id}/knowledge` 提供健康、目录、参数和知识。POST `/exhibits/{id}/runs` 接收 `{params, seed}`。GET `/runs/{id}` 查询状态及完成结果，DELETE `/runs/{id}` 请求取消。POST `/exhibits/{id}/compare` 接收同种子的 2–3 组参数。错误为 `{error:{code,message}}`。

Trace envelope 包含 schema_version、algorithm_id、run_id、seed、events、result、elapsed_ms。每个事件含 step、phase、event_type、state、metrics、explanation、code_reference。state 可以携带可视图块 `views`，以及用于原始数据检查的字段。展示计时使用后端本机单次测量，适用于观察，受到运行规模与运行环境影响。

## 参数与资源

由展品注册参数定义消费类型与默认值，执行函数负责跨字段校验与数据集限额。用户文本始终作为数据。API 只监听回环地址，本地 Vite 代理同源 API。Python 3.12 由 uv 管理依赖，npm 锁定 JavaScript 依赖。

## Tutor 扩展

后续 Tutor 可以接受已校验的展品 ID、知识内容、参数和当前 TraceEvent 并返回结构化解释。保持解释服务与执行入口分离，候选配置仍经现有 Schema 验证。
