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
    Views --> Browser
    Browser --> Http[FastAPI 路由与 HTTP Schema]
    Http --> Registry[展馆目录与展品注册]
    Http --> Jobs[任务队列与实验执行]
    Http --> Markdown[展品 Markdown]
    Registry --> Exhibits[独立算法展品]
    Jobs --> Core[参数与 Trace]
    Exhibits --> Core
    Exhibits --> Math[共享策略计算]
```

`backend/app/core.py` 提供参数校验、实验回调和轨迹协议。`engine.execute()` 供基准测试、预览和同步测试使用，`JobStore` 管理 HTTP 任务的提交、查询和取消。两者进入同一计算路径。注册表通过算法模块的 `EXHIBITS` 装载元数据，算法模块只能依赖 `core` 或同包私有共享计算。HTTP 和画布分别由 `schemas.py` 与 `view_schema.py` 描述，路由负责将外部请求映射到注册表和执行入口。浏览器的协议类型从 OpenAPI 派生。

前端入口装配路由与 TanStack Query。页面负责组合业务流程，组件负责交互，画布只消费已计算的图块。HTTP 提交、轮询和取消在 `frontend/src/engine/api.ts`，组件级任务状态在 `useExperimentJob`。依赖约束由 Python AST 与 TypeScript 模块分析执行。

## 状态与数据所有权

| 概念 | 权威位置 | 生命周期 |
| --- | --- | --- |
| 展馆、学习顺序及目录排序 | `backend/app/registry.py` | 服务装载时建立，目录缓存可由 API 重取 |
| 展品参数、默认值、预设和计算 | 各算法模块的 `EXHIBITS` 与回调 | 每次运行校验并生成独立配置和随机源 |
| 快照、源码位置、帧与字节上限 | `backend/app/core.py` 的 `Trace` | 每次运行创建，完成后由浏览器回放 |
| HTTP 字段、画布形状与默认种子 | `backend/app/schemas.py`、`backend/app/view_schema.py` | 服务启动后由 OpenAPI 发布。浏览器生成物由 CI 验证同步 |
| 排队、完成、错误和取消状态 | `backend/app/engine.py` 的 `JobStore` | 进程内有界存储，终态按时回收，进程退出后清空 |
| 中文知识和执行源码 | `content/exhibits/<id>.md` 与实际运行模块 | 随当前检出版本提供，内容与注册 ID 双向校验 |
| 缩略图来源、选择和缓存 | 展品 `preview` 图块类型与服务端 `/api/previews` | 从固定参数和种子的真实运行派生，按进程缓存 |
| 目录、详情、预览与知识的浏览器副本 | TanStack Query | 缓存 API 响应，允许重新获取 |
| 主题、收藏、最近访问与成功运行配置 | Zustand `usePreferences` | 浏览器持久化，保留 `algorithm-museum-v1` 键和既有格式 |
| 参数草稿和回放位置 | `LabExperiment` | 随展品切换重建，成功运行后保存提交时配置 |
| 比较选项、并排结果及同步进度 | `Compare` | 随比较区域挂载，离开该区域会取消进行中的任务 |
| 任务提交、等待、过时结果 | `api.ts` 与 `useExperimentJob` | 组件级生命周期，迟到的任务确认仍触发后端取消 |
| 本地进程和日志 | `scripts/start`、`scripts/stop`、`.museum` | 每个检出目录有自己的 PID 记录与标准输出日志 |

## 技术方案与边界

| 范围 | 当前方案 |
| --- | --- |
| 数值计算 | Python 3.12、NumPy 与可读算法，ufunc 和少量共享数学函数由独立数值用例检查 |
| HTTP、执行与错误 | FastAPI、Pydantic、回环 Uvicorn、有界线程池，合作式取消和截止。返回稳定错误码，未知计算异常使用后端标准日志 |
| 本地访问 | Uvicorn 监听回环，Vite 同源代理，TrustedHost、写请求来源限制和请求体限制。V1 以本地单用户为产品边界 |
| 前端和视觉 | React、TypeScript、React Router、Vite；SVG/HTML 组合，颜色、主题和布局在 `frontend/src/styles.css`，视觉原则见 [视觉规范](DESIGN_SYSTEM.md) |
| 知识和代码 | Markdown、GFM、KaTeX、Highlight.js；知识面板随实验路由加载 |
| 测试和构建 | uv 与 npm 锁定依赖，pytest 验证计算、API 和模块边界，TypeScript 校验与 Vite 构建，Playwright 在 Chromium 跑真实页面；`scripts/test` 是本地和 CI 的入口 |

## 架构决策记录

| 决策 | 方案比较与取舍 | 自动约束 |
| --- | --- | --- |
| 实验执行的配置校验与限额 | HTTP 仍在排队前拒绝非法字段，同步调用者和任务线程共享已校验执行路径。把校验挪进线程会改变错误时机，继续双重校验会重复业务规则。Trace 在发射与最终结果阶段使用同一字节上限。 | API 校验时点、单次字段校验、事件与结果合计大小回归 |
| 共享策略计算 | 裁剪目标和对数概率是已经复用的公式，放在同领域私有模块。各展品保留训练与教学事件，取消 GRPO 对 PPO 展品的依赖。继续复用展品文件会使两个展品共同变更，另建通用学习框架会扩大接口。 | 梯度、边界、默认参数与预设回归、Python 依赖约束 |
| 浏览器任务生命周期 | 客户端 API 独占 HTTP 协议，React hook 管理当前任务句柄与过时响应。每个页面独立实现会分散取消时序，全局任务状态会让不同实验页面耦合。 | 延迟提交确认、切换面板时取消轮询的浏览器回归 |
| 展品端到端验收来源 | Playwright 从发布内容枚举测试，Python 校验内容与注册 ID 完全对应。保留每展品独立病例和并行，删除手工 ID 清单及重复数量。 | 注册/内容集合、展馆归属、每个默认和预设的源码行号，Chromium 按展品单独运行 |
| 前后端依赖约束 | 使用已有 Python AST 与 TypeScript 模块解析检查方向，前端额外检查循环。规则随真实模块边界维护，无需增加本地 Lint 框架。 | `scripts/test` 和 GitHub Actions；用违规导入和前端循环检验守卫会拒绝变更 |
| HTTP 与画布协议 | FastAPI Schema 同时描述实际响应并生成 TypeScript。预览与轨迹共用 `kind` 判别类型，保留展品自有字段。生成器仅在开发和 CI 使用。 | OpenAPI 一致性、所有默认与预设的 JSON 往返检查、生成物漂移检查、渲染分支穷尽性 |

## 优化任务池

| 状态 | 范围 | 确认结果或下一步 |
| --- | --- | --- |
| 已迁移 | 后端执行、策略公式、浏览器任务、展品发现 | 旧入口与重复实现已删除，回归见 [测试报告](TEST_REPORT.md) |
| 已迁移 | 测试边界与并行 worktree | 建立模块依赖守卫和 CI，E2E 进程支持各自端口 |
| 已迁移 | HTTP 与画布契约 | API、预览、Trace 和种子设置都从同一份后端 Schema 派生，删除手写 TypeScript 协议 |
| 待实施 | 展馆图标和导航边界 | 图标选择曾经由站点 Shell 及页面共同负责，实验导航也直接依赖 Shell。归拢图标选择，把专用导航放回其实验调用方 |
| 待实施 | 实验草稿与异步图片 | CNN 图片加载用旧回调的完整配置，可能覆盖同时编辑的种子或选项。用确定性浏览器用例校验单字段更新和过时图片 |
| 待评估 | 参数编辑器 | 图搜索和散点的输入校验与画布编辑有不同职责。先记录字符、边界和尺寸差异，再选择能保持输入兼容的方案 |
| 待评估 | 启停、健康、日志与缓存 | 默认端口、进程接管和预览选择分布在多个位置。先从真实启停与负载测试界定需要封装的状态，再决定改动 |
| 待确认 | 产品范围与破坏性迁移 | 跨设备账号、对外部署、持久任务、流式 Trace 及大型输入会改变 V1 授权与资源模型。现有版本保持本地运行和完整 Trace 下载，独立治理继续 |
