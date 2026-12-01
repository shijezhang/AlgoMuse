# 架构地图与治理

本地算法博物馆在回环地址提供 6 个展馆和 20 个教学实验。浏览器负责呈现、编辑参数和回放，算法在本机 CPU 上执行。公开行为以 [技术设计](TECHNICAL_DESIGN.md)、运行时 OpenAPI 和端到端验证为准。V1 的教学边界见 [已知限制](LIMITATIONS.md)。

## 依赖方向

```mermaid
flowchart TD
    Routes[React 路由与页面] --> UI[组件与交互]
    Routes --> Browser[浏览器实验客户端与偏好]
    UI --> Browser
    Routes --> Views[轨迹可视化]
    UI --> Views
    Views -->|协议类型| Browser
    Browser --> Http[FastAPI 路由与 HTTP Schema]
    Http --> Registry[展馆目录与展品注册]
    Http --> Jobs[任务队列与实验执行]
    Http --> Resources[展品知识与预览]
    Resources --> Markdown[展品 Markdown]
    Resources --> Registry
    Resources --> Jobs
    Registry --> Exhibits[独立算法展品]
    Jobs --> Core[参数与 Trace]
    Exhibits --> Core
    Exhibits --> Math[策略与注意力共享计算]
```

`backend/app/core.py` 提供参数校验、实验回调和轨迹协议。`engine.execute()` 供基准测试、预览和同步测试使用，`JobStore` 管理 HTTP 任务的提交、查询和取消。两者进入同一计算路径。注册表通过算法模块的 `EXHIBITS` 装载元数据，算法模块只能依赖 `core` 或同包私有共享计算。HTTP 和画布分别由 `schemas.py` 与 `view_schema.py` 描述，路由负责将外部请求映射到注册表和执行入口。浏览器的协议类型从 OpenAPI 派生。

前端入口装配路由与 TanStack Query。页面负责组合业务流程，组件负责交互，画布只消费已计算的图块。HTTP 提交、轮询和取消在 `frontend/src/engine/api.ts`，组件级任务状态在 `useExperimentJob`。依赖约束由 Python AST 与 TypeScript 模块分析执行。

| 模块入口 | 直接依赖与责任 |
| --- | --- |
| `main.py`、`schemas.py`、`view_schema.py` | 路由、回环访问控制及错误响应。Schema 消费 `core` 和 `engine` 的参数、任务定义，并在 OpenAPI 发布画布协议 |
| `registry.py`、`exhibit_resources.py` | 注册表导出只读映射及目录，公开算法模块导出 `EXHIBITS`。展品资源从注册表读取知识与运行函数，通过 `engine` 生成预览 |
| `engine.py`、`core.py`、`algorithms/` | 队列依赖执行核心，展品导入核心及私有计算模块，运行逻辑保持框架独立 |
| `frontend/src/main.tsx`、`pages/`、`components/` | 入口装配路由。`Museum` 渲染目录与收藏，`Lab` 组合实验状态和交互，页面复用展馆图标、导航及专用组件 |
| `frontend/src/engine/`、`visualizations/` | API 客户端、请求生命周期、持久化偏好与派生协议。图形按 `kind` 消费同一协议，CSS 提供主题和显示参数 |
| `scripts/`、`.github/workflows/verify.yml` | 本地进程、锁定安装、基准、契约类型生成及完整测试。CI 复用同一个测试入口 |

## 状态与数据所有权

| 概念 | 权威位置 | 生命周期 |
| --- | --- | --- |
| 展馆、学习顺序及目录排序 | `backend/app/registry.py` | 服务装载时建立，目录缓存可由 API 重取 |
| 展品参数、默认值、预设和计算 | 各算法模块的 `EXHIBITS` 与回调 | 每次运行校验并生成独立配置和随机源 |
| 快照、源码位置、帧与字节上限 | `backend/app/core.py` 的 `Trace` | 每次运行创建，完成后由浏览器回放 |
| HTTP 字段、画布形状、默认种子与比较组数 | `backend/app/schemas.py`、`backend/app/view_schema.py` | 由 OpenAPI 发布。浏览器生成物由 CI 验证同步 |
| 排队、完成、错误和取消状态 | `backend/app/engine.py` 的 `JobStore` 与 `JobStatus` | 由 ASGI 生命周期创建与关闭，内存有界，终态按时回收 |
| 中文知识和执行源码 | `content/exhibits/<id>.md` 与实际运行模块 | 随当前检出版本提供，内容与注册 ID 双向校验 |
| 缩略图来源、选择和缓存 | 展品 `preview` 及 `backend/app/exhibit_resources.py` | 从默认实验派生，整份目录快照占一个缓存项 |
| 目录、详情、预览与知识的浏览器副本 | TanStack Query | 缓存 API 响应，允许重新获取 |
| 主题、收藏、最近访问与成功运行配置 | Zustand `usePreferences` | 浏览器持久化，保留 `algorithm-museum-v1` 键和既有格式 |
| 参数草稿和回放位置 | `LabExperiment` | 随展品切换重建，编辑合入当前草稿，成功后保存提交时配置 |
| 比较选项、并排结果及同步进度 | `Compare` | 随比较区域挂载，离开该区域会取消进行中的任务 |
| 任务提交、等待、过时结果 | `api.ts` 与 `useExperimentJob` | 组件级生命周期，迟到的任务确认仍触发后端取消 |
| 本地服务设置 | `config/local-services.json` 与已有环境变量 | 启停脚本、Vite 和 Playwright 共用回环地址，测试端口可以独立覆盖 |
| 本地进程和日志 | `scripts/local_services.py` 与 `.museum` | 每个检出目录串行启停，独立持有 PID 和标准输出日志，部分启动失败会回收子进程 |

## 技术方案与边界

| 范围 | 当前方案 |
| --- | --- |
| 数值计算 | Python 3.12、NumPy 与可读算法，ufunc 和少量共享数学函数由独立数值用例检查 |
| HTTP、执行与错误 | FastAPI、Pydantic、回环 Uvicorn、有界线程池，合作式取消和截止。返回稳定错误码，未知计算异常使用后端标准日志 |
| 本地访问 | Uvicorn 监听回环，Vite 同源代理，TrustedHost、写请求来源限制和请求体限制。V1 以本地单用户为产品边界 |
| 前端和视觉 | React、TypeScript、React Router、Vite；SVG/HTML 组合，颜色、主题和布局在 `frontend/src/styles.css`，视觉原则见 [视觉规范](DESIGN_SYSTEM.md) |
| 知识和代码 | Markdown、GFM、KaTeX、Highlight.js；知识面板随实验路由加载 |
| 测试和构建 | uv 与 npm 锁定依赖。pytest 和 Starlette TestClient 验证计算与 API，AST 与 TypeScript 校验依赖，Vite 生产构建，Playwright 在 Chromium 跑真实页面。`scripts/test` 是本地和 CI 的入口 |

## 架构决策记录

| 决策 | 方案比较与取舍 | 自动约束 |
| --- | --- | --- |
| 实验执行的配置校验与限额 | HTTP 仍在排队前拒绝非法字段，同步调用者和任务线程共享已校验执行路径。把校验挪进线程会改变错误时机，继续双重校验会重复业务规则。Trace 在发射与最终结果阶段使用同一字节上限。 | API 校验时点、单次字段校验、事件与结果合计大小回归 |
| 共享策略计算 | 裁剪目标和对数概率是已经复用的公式，放在同领域私有模块。各展品保留训练与教学事件，取消 GRPO 对 PPO 展品的依赖。继续复用展品文件会使两个展品共同变更，另建通用学习框架会扩大接口。 | 梯度、边界、默认参数与预设回归、Python 依赖约束 |
| 浏览器任务生命周期 | 客户端 API 独占 HTTP 协议，React hook 管理当前任务句柄与过时响应。每个页面独立实现会分散取消时序，全局任务状态会让不同实验页面耦合。 | 延迟提交确认、切换面板时取消轮询的浏览器回归 |
| 展品端到端验收来源 | Playwright 从发布内容枚举测试，Python 校验内容与注册 ID 完全对应。保留每展品独立病例和并行，删除手工 ID 清单及重复数量。 | 注册/内容集合、展馆归属、每个默认和预设的源码行号，Chromium 按展品单独运行 |
| 前后端依赖约束 | 使用已有 Python AST 与 TypeScript 模块解析检查方向，前端额外检查循环。规则随真实模块边界维护，无需增加本地 Lint 框架。 | `scripts/test` 和 GitHub Actions；用违规导入和前端循环检验守卫会拒绝变更 |
| HTTP 与画布协议 | FastAPI Schema 同时描述实际响应并生成 TypeScript。预览与轨迹共用 `kind` 判别类型，保留展品自有字段。生成器仅在开发和 CI 使用。 | OpenAPI 一致性、所有默认与预设的 JSON 往返检查、生成物漂移检查、渲染分支穷尽性 |
| 注意力计算 | 自注意力和 Decoder 共用缩放点积与因果遮罩。各展品持有投影与教学轨迹，Decoder 传入计量矩阵乘法以保留缓存与 MAC 口径。将整个 Decoder 统一为各展品框架会把其训练和回放一起带入。 | 自注意力归一化、Decoder 因果性、缓存一致性、双种子默认及预设对照 |
| 预览缓存 | 按完整目录响应缓存，排序展品持有早期帧的选择策略。按展品保存固定 24 项会在目录超过容量时重复执行。 | 26 个展品的缓存回归，真实预览对照 |
| 本地运行与资源释放 | 启停共用 PID 判定和 worktree 内的锁。启动完成前跟踪真实子进程，并在失败时回收。HTTP 任务队列随 ASGI 启停，在关闭时发出取消信号。 | 残留 PID、部分启动失败、队列关闭与服务重启隔离 |
| 导航、视觉与草稿 | 展馆图标集中在组件入口，实验导航由实验页组合。媒体条件由样式表持有，图片解码在组件内判断新旧顺序，草稿以单字段合入。 | 目录与学习顺序、两个响应式断点、延迟图片及最新草稿回归 |

## 优化任务池

| 状态 | 范围 | 确认结果或下一步 |
| --- | --- | --- |
| 已迁移 | 后端执行、策略公式、浏览器任务、展品发现 | 旧入口与重复实现已删除，回归见 [测试报告](TEST_REPORT.md) |
| 已迁移 | 测试边界与并行 worktree | 建立模块依赖守卫和 CI，E2E 进程支持各自端口 |
| 已迁移 | HTTP 与画布契约 | API、预览、Trace 和种子设置都从同一份后端 Schema 派生，删除手写 TypeScript 协议 |
| 已迁移 | 导航与视觉 | Shell、展品导航和图标各自拥有入口，CSS 持有图表配色及布局条件 |
| 已迁移 | 实验草稿与异步图片 | 更换图片、手动编辑矩阵、重置及离开展品会使相应的旧解码失效。放大画布只隐藏设置，保留当前草稿。既有本地存储格式保留 |
| 已迁移 | 参数类型与编辑器 | Python 参数种类和默认值经 OpenAPI 生成，核心校验由后端负责。浏览器独立投影尚在编辑的原始文本，支持已存在的单行网格和全角逗号 |
| 已迁移 | 启停、健康、日志与缓存 | 共享本地运行配置，启停按 worktree 串行，启动失败回收。任务生命周期与错误码有明确所有权，预览缓存整份目录 |
| 待确认 | 产品范围与破坏性迁移 | 跨设备账号、对外部署、持久任务、流式 Trace 及大型输入会改变 V1 授权与资源模型。结构化网格和散点参数会影响公开文本输入及旧浏览器数据。多文件源码面板会扩展知识 API |

全局搜索允许查找展馆词和多个关键词，目录筛选使用展品词和连续查询，并与难度及技术标签组合。编辑画布展示仍在修改的字符串，最终实验入口统一校验。两组差异都在已有页面上可观察。

## 验收证据

| 验收项 | 检查 |
| --- | --- |
| 权威规则与删除旧实现 | 参数、任务状态、画布、图标、启动配置各有明确入口，跨端派生文件受同步门禁约束。上表记录已迁移职责和需要产品确认的迁移 |
| 模块边界与并行扩展 | 公共展品按模块和同名内容注册，依赖检查拒绝 Python 跨展品导入、前端反向依赖和循环。E2E 可按 worktree 使用独立端口 |
| 既有使用与资料 | 全部 20 展品在真实 Chromium 操作，覆盖编辑、运行、播放、比较、源码及知识。独立核对默认与预设的 API 数据，浏览器回归覆盖本地配置重载、主题、收藏和最近访问 |
| 自动验证与运行约束 | 安装、生成物、测试、构建、启停探针和独立复审的实测结果见测试报告。GitHub 工作流可在发布分支后运行 [测试报告](TEST_REPORT.md) |
