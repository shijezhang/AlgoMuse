# Algorithm Museum · 算法博物馆

**把 SVM 的核函数从 Linear 换成 RBF，看看直线分不开的点会被怎样分开。** Algorithm Museum 是一个本地交互式实验室。你可以修改数据、运行算法，再把时间轴拖回结果发生变化的那一步。

**26 个实验 · 6 大展馆 · 4 条学习路径 · 本机 CPU 运行**

[本地开馆](#本地开馆) · [挑一个实验](#挑一个实验) · [展馆地图](#展馆地图) · [开发与验证](#开发与验证)

![SVM 的 XOR 预设运行结果。RBF 决策边界穿过两类点之间，方形标记表示支持向量。](docs/images/svm-lab.png)

*实机截图。SVM 在 XOR 样本上拟合出的 RBF 决策边界。*

## 本地开馆

准备 **Node.js 22.12 或更新版本、npm 和 uv**。首次安装会下载依赖，并由 uv 准备锁定的 Python 3.12 环境。在仓库根目录运行下面两条命令。

```bash
./scripts/setup
./scripts/start
```

打开 [AlgoMuse 本地首页](http://127.0.0.1:5173/)，按 **Cmd/Ctrl + K** 搜索感兴趣的算法。

> [!TIP]
> 第一次来，可以从「排序算法对比」开始。选择快速排序并运行实验，打开时间轴下方的「关键事件」，直接跳到一次「分区完成」，观察基准元素落在什么位置。

默认网页端口为 `5173`，API 为 `8000`。需要换端口时，在启动前设置 `MUSEUM_WEB_PORT` 和 `MUSEUM_API_PORT`。用 `./scripts/stop` 停止服务，运行日志位于 `.museum/web.log` 和 `.museum/api.log`。

## 挑一个实验

### 调高 Top-P，会多出哪些候选？

进入 [LLM 推理采样](http://127.0.0.1:5173/exhibits/llm-sampling)，打开「实验对比」，让两组使用同一份合成 Logits 和同一个随机种子。把 Top-P 分别设为 **0.50** 和 **0.95**。在「理论概率」里看哪些 Token 被纳入，再切换到「实际采样频率」，观察重复抽样与理论值有多接近。

![Top-P 0.50 与 0.95 的并排实验。左图有 2 个候选，右图有 4 个，下面列出两组实际采样指标。](docs/images/sampling-comparison.png)

### 在 GridWorld 放一堵墙，Agent 会怎样绕过去？

进入 [Q-Learning](http://127.0.0.1:5173/exhibits/q-learning)，用地图画笔加一块障碍，重新训练。先跳到一次 **Bellman 更新**，看看奖励和后继最大 Q 怎样改变当前格子的动作价值。再看最后的贪心评估，沿着网格上的路线检查策略。

![Q-Learning 的 GridWorld 贪心路线与 Q-Table。网格标出起点、障碍和抵达右下角的路线，表格按位置列出四个方向的动作价值。](docs/images/q-learning-grid.png)

## 一次实验怎样走完

```mermaid
flowchart LR
    Input["编辑输入和参数"] --> Run["本地 Python 计算"]
    Run --> Replay["播放或跳转 Trace"]
    Replay --> Save["保存快照"]
    Save --> Restore["恢复实验"]
    Save --> Compare["并排比较"]
```

在回放中暂停、单步，或按真实的关键事件跳转。遇到大矩阵可以将画布放大至 **200%**，按 **Escape** 退出。选中一帧后，「执行 Trace」展示当时的数据，「Python 源码」会定位到对应的计算步骤。「原理与数学」可以随时打开，核对公式和实际指标。

实验快照保存输入、参数、随机种子和结果摘要，恢复时按原配置重新运行。首页可以查看和删除历史快照。支持比较的展品可以只改一个参数，也可以用共同种子比较两份快照。主题、收藏、学习进度和快照保存在当前浏览器。

## 展馆地图

可以跳进感兴趣的展品，也可以打开 [学习路径](http://127.0.0.1:5173/learning)，沿四条路线逐个标记已学内容。展品里的「相关算法与学习顺序」能帮你找到前置知识与进阶实验。

| 展馆 | 你可以看到什么 | 展品 |
| --- | --- | --- |
| [经典算法](http://127.0.0.1:5173/galleries/classical) | 数组怎么分区，搜索怎样找到路径 | 排序算法对比、图搜索、动态规划 |
| [机器学习](http://127.0.0.1:5173/galleries/machine-learning) | Loss 怎样下降，分类器在哪里画线 | 梯度下降、K-Means、决策树、PCA、SVM |
| [深度学习](http://127.0.0.1:5173/galleries/deep-learning) | 梯度怎样反传，归一化沿哪条轴计算 | MLP 与反向传播、CNN 卷积、RNN、归一化机制 |
| [大语言模型](http://127.0.0.1:5173/galleries/llm) | 从 Token 到下一项预测，每步算了什么 | BPE、Self-Attention、Transformer、RoPE、KV Cache、LLM 推理采样 |
| [模型后训练](http://127.0.0.1:5173/galleries/post-training) | 奖励、偏好和概率比值怎样影响策略 | SFT、Q-Learning、PPO、DPO、GRPO |
| [AI Agent](http://127.0.0.1:5173/galleries/agent) | 检索到了什么、记住了什么、调用了哪个工具 | RAG、Agent 记忆、Agent 执行与决策 |

表中的展馆链接在本地服务启动后可用。

## 开发与验证

React / TypeScript 前端在 [`frontend`](frontend)，FastAPI 和计算实现在 [`backend`](backend)，中文展品内容在 [`content/exhibits`](content/exhibits)。前后端依赖分别由 [npm 锁文件](frontend/package-lock.json) 和 [uv 锁文件](backend/uv.lock) 固定。本地服务启动后可打开 [API 文档](http://127.0.0.1:8000/docs)。

```bash
./scripts/setup --with-browser
./scripts/test
./scripts/benchmark
```

`scripts/test` 运行 pytest、TypeScript 检查、Vite 生产构建和 Playwright Chromium 用例。浏览器测试独立使用端口 `8030` 和 `5183`。

- **新增展品** · [实现规范](docs/ALGORITHM_SPEC.md)、[技术设计](docs/TECHNICAL_DESIGN.md)、[视觉规范](docs/DESIGN_SYSTEM.md)
- **查看进度** · [产品需求](docs/PRD.md)、[V2.0 开发计划](docs/V2.0_DEVELOPMENT_PLAN.md)、[开发进度](docs/DEVELOPMENT_PROGRESS.md)、[更新日志](CHANGELOG.md)
- **查看验证结果** · [测试报告](docs/TEST_REPORT.md)、[已知限制](docs/LIMITATIONS.md)
