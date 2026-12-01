# Algorithm Museum

本项目包含本地 FastAPI 后端、React 前端和中文展品内容。通过 `scripts/setup` 安装，`scripts/start` 启动，`scripts/test` 验证，`scripts/stop` 停止。
公开实验协议见 [技术设计](docs/TECHNICAL_DESIGN.md)。新增展品的实现与验收要求见 [算法规范](docs/ALGORITHM_SPEC.md)。变更完成后同步项目进度和实际测试报告。
模块依赖、状态所有权、决策与任务池见 [架构地图与治理](docs/ARCHITECTURE_GOVERNANCE.md)。修改 HTTP 或画布 Schema 后用 `scripts/api-types` 更新客户端派生类型。
