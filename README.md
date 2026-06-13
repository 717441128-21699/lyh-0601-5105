# 网络设备配置管理系统 (NetCMDB)

企业级网络设备配置自动化管理平台，支持配置快照采集、差异比对、风险评估、工单审批、自动回滚、合规报告等全生命周期管理。

## 功能特性

- 🔄 **自动扫描**: 每日自动采集所有网络设备配置快照
- 📊 **差异比对**: 与历史版本逐行比对，标记新增/修改/删除行
- ⚠️ **风险评估**: 按涉及模块（接口/路由/安全策略）计算风险等级
- 🎫 **工单系统**: 高风险变更自动生成恢复工单，支持审批流程
- ↩️ **自动回滚**: 审批通过后一键回滚并验证配置一致性
- 📦 **备份归档**: 按天自动归档，支持历史版本查询与导出
- 📈 **合规报告**: 每日生成带趋势图表的PDF和Excel报告
- 🏆 **健康评分**: 月度健康度评分，漂移率超标自动审查
- 📝 **审计日志**: 所有操作完整记录，异常实时推送企业群
- 🚀 **高并发**: 支持数千台设备每天多次配置变动处理

## 技术栈

### 后端
- Python 3.11 + FastAPI
- PostgreSQL + SQLAlchemy (async)
- Redis (缓存/会话)
- RabbitMQ (消息队列)
- Celery + APScheduler (任务调度)

### 前端
- React 18 + TypeScript
- Ant Design Pro
- ECharts (图表)
- Axios (HTTP客户端)

### 部署
- Docker Compose
- Nginx (前端反向代理)

## 快速开始

### 环境要求
- Docker >= 20.10
- Docker Compose >= 2.0

### 启动服务
```bash
docker-compose up -d
```

### 访问地址
- 前端管理界面: http://localhost:3000
- 后端API文档: http://localhost:8000/docs
- RabbitMQ管理: http://localhost:15672 (netcmdb / netcmdb_pass)

### 默认账号
- 管理员: admin / admin123
- 普通用户: user / user123

## 项目结构
```
.
├── backend/                 # 后端服务
│   ├── app/
│   │   ├── api/            # API路由
│   │   ├── core/           # 核心配置
│   │   ├── models/         # 数据库模型
│   │   ├── schemas/        # Pydantic模型
│   │   ├── services/       # 业务逻辑
│   │   ├── workers/        # 异步任务
│   │   └── scheduler/      # 定时任务
│   └── tests/              # 测试
├── frontend/               # 前端应用
│   ├── src/
│   │   ├── components/    # 公共组件
│   │   ├── pages/         # 页面组件
│   │   ├── services/      # API服务
│   │   └── stores/        # 状态管理
└── docker-compose.yml     # 编排配置
```
