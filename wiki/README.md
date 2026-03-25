# Mac M4 Docker Agent 架构 Wiki

Ray-Corp 本地部门容器化部署文档中心

## 快速链接

- [入门指南](getting-started.md) - 快速开始部署
- [架构设计](architecture/overview.md) - 系统架构详解
- [Bridge API](api/bridge.md) - Agent Bridge 接口文档
- [部署指南](guides/deployment.md) - 生产环境部署
- [故障排查](guides/troubleshooting.md) - 常见问题解决

## 项目概述

在 Mac Mini M4 上部署多 Agent Docker 架构：

- **HR 容器**: 管理中心，带 Docker 权限，接收 CEO 任务
- **Work 容器**: 工作部门（游戏/测试/AI/QA），由 HR 动态创建
- **Agent Bridge**: A2A 通信，支持 CEO → HR → Work 任务链

## 核心特性

- 🐳 Docker-in-Docker: HR 容器管理其他容器
- 🔗 Bridge 通信: HTTP + ACK 可靠消息传递
- 📁 共享存储: WebDAV + Volume 文件交换
- 🔄 自动扩缩: HR 按需创建/销毁 Work 容器

## 适用场景

- 本地 AI Agent 集群管理
- 跨云-边 Agent 协同
- 任务分发和状态收集

## 团队成员

- 创建者: @xurobert
- 架构设计: Kimi Claw (CEO Agent)

## 最新更新

- 2026-03-25: 添加 Bridge 通信支持
- 2026-03-25: 初始版本发布
