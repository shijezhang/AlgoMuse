# Algorithm Museum · 算法博物馆

运行真实算法，逐步检查计算过程。六大展馆提供 26 个交互实验，涵盖经典算法、机器学习、深度学习、大语言模型、模型后训练和 AI Agent。每个展品包含参数、播放时间轴、轨迹、指标、中文知识和当前运行所用的 Python 源码。

## 本地运行

需要 Node.js 22.12 或更新、npm 与 uv。uv 会根据锁文件使用 Python 3.12。首次安装会获取依赖，启动后使用本机 CPU。

```bash
./scripts/setup
./scripts/start
```

访问 [http://127.0.0.1:5173](http://127.0.0.1:5173)。停止服务运行 `./scripts/stop`。默认 API 端口为 8000，网页端口为 5173。需要换端口时可在运行 `./scripts/start` 前设置 `MUSEUM_API_PORT` 和 `MUSEUM_WEB_PORT`。日志在 `.museum/api.log` 和 `.museum/web.log`。

## 使用实验室

按 Cmd/Ctrl + K 搜索展品。进入实验室后，修改参数或选择预设，再点击「运行实验」。支持暂停、单步、拖动时间轴和按真实关键事件跳转。用「放大画布」展开图表，并将缩放比例调至 200% 阅读大矩阵。Escape 可退出放大。

在展品的「实验快照」里命名并保存当前配置与结果摘要。首页的「实验快照」可查看、恢复或删除历史实验。恢复时用原输入、参数和随机种子重新计算。「实验对比」支持在其余条件一致时调整单个参数。带对比入口的展品也可选择两份命名快照，以一个共同种子比较整组配置。

在「学习路径」里按顺序学习并勾选已学展品。详情页的「相关算法与学习顺序」提供前置与进阶入口。学习进度、主题、收藏和快照保存在当前浏览器。

| 展馆 | 展品 |
| --- | --- |
| 经典算法 | 排序算法对比、图搜索、动态规划 |
| 机器学习 | 梯度下降、K-Means、决策树、PCA、SVM |
| 深度学习 | MLP 与反向传播、CNN 卷积、RNN、归一化机制 |
| 大语言模型 | BPE、Self-Attention、Transformer、RoPE、KV Cache、LLM 推理采样 |
| 模型后训练 | SFT、Q-Learning、PPO、DPO、GRPO |
| AI Agent | RAG、Agent 记忆、Agent 执行与决策 |

## 开发和验证

```bash
./scripts/setup --with-browser
./scripts/test
./scripts/benchmark
```

`scripts/test` 运行 pytest、TypeScript/Vite 构建及 Playwright Chromium 测试。浏览器测试使用独立的 8030 和 5183 端口。服务运行后可在 [本地 API 文档](http://127.0.0.1:8000/docs) 查看接口及类型。

前端位于 `frontend`，后端及算法位于 `backend`，学习内容位于 `content/exhibits`。主要依赖由 `frontend/package-lock.json` 和 `backend/uv.lock` 锁定。

- [产品需求](docs/PRD.md)、[技术设计](docs/TECHNICAL_DESIGN.md)、[视觉规范](docs/DESIGN_SYSTEM.md)
- [新增展品指南](docs/ALGORITHM_SPEC.md)、[V2.0 开发计划](docs/V2.0_DEVELOPMENT_PLAN.md)、[开发进度](docs/DEVELOPMENT_PROGRESS.md)
- [测试报告](docs/TEST_REPORT.md)、[已知限制](docs/LIMITATIONS.md)、[更新日志](CHANGELOG.md)
