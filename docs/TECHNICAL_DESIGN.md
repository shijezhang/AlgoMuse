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

## 运行细节

- 默认最多 2 个工作线程、6 个排队与运行中的实验。内存保留最多 12 个记录，终态记录在后续提交时按 30 分钟回收。直接查询端点返回同一结构的运行状态及结果。
- 设置、搜索和播放由浏览器处理。局部图像采样将选中的图像转换为参数矩阵，卷积全部在后端计算。Python 源码和 Markdown 均来自项目内已注册展品。
- 输入限制以请求体 300 KB、展品独立范围、每次运行 2,000 帧及 8 MB 为边界。任务信号由 `Trace.check()` 和事件发射处理。前端取消或离开展品时停止状态轮询并通知后端。测试验证排队与进行中两种取消。

## 技术决策

1. NumPy 与 Python 负责状态转移和解析梯度。SVM 通过锁定版本的 scikit-learn SVC 调用 libsvm。数值差分、独立参考和模型参数重建用于校验算法。
2. 以事件快照回放作为小规模实验默认协议。保留必要的中间量和可重放种子，训练和大图按明确规则抽样。
3. 使用统一运行组件和多种原生 SVG/HTML 视图。新增展品可组合已有图块，另有展品专用数据和参数；源代码和 LaTeX 只在实验路由加载。
4. 教学策略、模型及数据流程均在受校验的配置下执行。RAG 模板与规则 Agent 的边界随展品内容说明。


## V2.0 兼容扩展

- `GET /catalog` 增加 `learning_paths`，每条路径包含 ID、标题、描述和有序展品 ID。展品详情增加 `relationships` 四种关系和 `compare_options` 多参数选项。路径和关联元数据维护于 `backend/app/learning.py`。
- `/compare` 仍使用同一个 Seed 执行 2–3 组输入。前端保留原有单参数比较，另支持以共同种子比较同一算法的两份快照。相同类型及标题的柱图和折线图共用坐标范围。同步进度按各自 Trace 的百分比映射，帧数可以不同。
- Trace 的 `schema_version` 仍为 `1.0`。关键事件使用原有 `event_type` 字段，例如 `partition`、`centroid_update`、`module`、`policy_update` 和 `tool_call`。载荷可协商 gzip。MLP 的规则网格用原点、间距和类别矩阵表示，前端按类别合并绘制。轨迹仍在完成后下载。
- `algorithm-museum-v1` 继续保存浏览器偏好、每算法最新成功配置与学习标记。命名快照使用 `algorithm-museum-snapshots-v1`，保留最多 50 条。每条快照保存数据版本、Trace 版本、算法 ID、创建时间、名称、完整输入参数和种子，以及最终指标和小型结果摘要。恢复时按当前展品参数定义填充缺省字段，并调用正常运行接口重算。删除操作更新本地记录。浏览器存储错误单独反馈，已完成的实验仍可回放。
- 页面退出、改参数或主动取消会中止当前延迟和 GET 轮询；如果已收到任务 ID，浏览器向后台请求取消。后端在算法检查点合作式终止执行。SVC 求解器设最大迭代数，并在原生调用返回后检查取消。
