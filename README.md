# Algorithm Museum · 算法博物馆

运行真实算法，逐步检查计算过程。六大展馆提供 20 个交互实验，涵盖经典算法、机器学习、深度学习、大语言模型、模型后训练和 AI Agent。每个展品包含参数、播放时间轴、轨迹、指标、中文知识和当前运行所用的 Python 源码。

## 本地运行

需要 Node.js 22.12 或更新、npm 与 uv。uv 会根据锁文件使用 Python 3.12。首次安装会获取依赖，启动后使用本机 CPU。

```bash
./scripts/setup
./scripts/start
```

访问 [http://127.0.0.1:5173](http://127.0.0.1:5173)。停止服务运行 `./scripts/stop`。默认 API 端口为 8000，网页端口为 5173。需要换端口时可在运行 `./scripts/start` 前设置 `MUSEUM_API_PORT` 和 `MUSEUM_WEB_PORT`。日志在 `.museum/api.log` 和 `.museum/web.log`。

启停脚本与 Vite 从 `config/local-services.json` 读取默认设置。每个 worktree 单独记录本地进程，共用机器时请选择不同的端口。

## 使用实验室

按 Cmd/Ctrl + K 搜索展品。进入实验室后，默认配置会生成初始快照。修改参数或选择预设后点击「运行实验」，可暂停、单步或拖动时间轴。使用「实验对比」在同一随机种子和其余相同参数下运行两至三组实验。实验参数在成功运行后保存，主题、收藏与最近访问保存在浏览器。

| 展馆 | 展品 |
| --- | --- |
| 经典算法 | 排序算法对比、图搜索、动态规划 |
| 机器学习 | 梯度下降、K-Means、决策树、PCA |
| 深度学习 | MLP 与反向传播、CNN 卷积、RNN |
| 大语言模型 | BPE、Self-Attention、Transformer、KV Cache |
| 模型后训练 | SFT、PPO、DPO、GRPO |
| AI Agent | RAG、Agent 执行与决策 |

## 开发和验证

```bash
./scripts/setup --with-browser
./scripts/test
./scripts/benchmark
```

`scripts/test` 运行 pytest、模块依赖检查、TypeScript/Vite 构建及 Playwright Chromium 测试。浏览器测试默认使用 8030 和 5183 端口。并行验证多个 worktree 时可分别设置 `MUSEUM_E2E_API_PORT` 与 `MUSEUM_E2E_WEB_PORT`。服务运行后可在 [本地 API 文档](http://127.0.0.1:8000/docs) 查看接口及类型。

修改后端 API 或画布 Schema 后运行 `./scripts/api-types` 更新浏览器类型。`scripts/test` 会检查派生文件是否同步。

前端位于 `frontend`，后端及算法位于 `backend`，学习内容位于 `content/exhibits`。主要依赖由 `frontend/package-lock.json` 和 `backend/uv.lock` 锁定。

- [产品需求](docs/PRD.md)、[技术设计](docs/TECHNICAL_DESIGN.md)、[视觉规范](docs/DESIGN_SYSTEM.md)
- [新增展品指南](docs/ALGORITHM_SPEC.md)、[开发计划](docs/DEVELOPMENT_PLAN.md)、[开发进度](docs/DEVELOPMENT_PROGRESS.md)
- [测试报告](docs/TEST_REPORT.md)、[已知限制](docs/LIMITATIONS.md)
- [架构地图、决策记录与优化任务池](docs/ARCHITECTURE_GOVERNANCE.md)
