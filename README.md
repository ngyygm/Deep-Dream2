<p align="center">
  <img src="docs/logo.jpeg" alt="Deep Dream 2" width="600">
</p>

<p align="center">
  <strong>dream-code 驱动的长期记忆服务</strong><br>
  <em>dream-code Powered Long-Term Memory Service</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-18-61DAFB?style=flat&logo=react&logoColor=black" alt="React">
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat&logo=postgresql&logoColor=white" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/Neo4j-5-018BFF?style=flat&logo=neo4j&logoColor=white" alt="Neo4j">
</p>

---

## Deep Dream 2 是什么？

Deep Dream 2 **不是"带 dream 功能的知识图谱工具"**，而是 **dream-code 自主编排的长期记忆服务**。

任何 Agent、用户、外部系统都可以通过 `dream-code` 统一接口存取记忆、触发梦境巩固、管理知识图谱。`dream-code` 是系统的灵魂——它第一个被实现，最后一个才被完善。

### 核心特性

- **dream-code 统一意图接口** — 用自然语言发送意图，系统自动分类、规划、执行
- **SSE 流式响应** — 意图分类、工具调用、思考过程、结果全程实时推送
- **确定性 Ingest 管道** — 相同输入永远产生相同的 PatchPlan
- **8 种梦境策略** — 自由联想、对比、时间桥、跨领域、孤儿收养、枢纽混音、跃迁、叙事
- **Patch 审批机制** — 所有变更走 Patch → approve → apply，零直接写入
- **混合搜索** — BM25 + pgvector + RRF 融合检索
- **Family/Version 双 ID** — 实体和关系带 bi-temporal 版本链

---

## 架构总览

<p align="center">
  <img src="docs/architecture.jpeg" alt="Architecture" width="800">
</p>

```
客户端 ──→ /v2/dream-code (SSE)  ──→ dream-code Engine
        ──→ /v2/* REST APIs      ──→ 直接操作

dream-code Engine = 意图分类 → 规划器 → 执行器
                    ↓
    ┌───────────────┼───────────────┐
    Ingest Pipeline  Dream Engine   Search Engine
    └───────────────┼───────────────┘
                    ↓
    PostgreSQL (写模型) + Neo4j (读模型投影) + pgvector (向量)
```

---

## 快速开始

### 1. 启动基础设施

```bash
# 克隆仓库
git clone https://github.com/ngyygm/Deep-Dream2.git
cd Deep-Dream2

# 启动 PostgreSQL + Neo4j
docker compose -f infra/docker-compose.yml up -d postgres neo4j

# 等待服务就绪
docker compose -f infra/docker-compose.yml logs -f postgres
```

### 2. 初始化数据库

```bash
# 安装依赖
pip install -e ".[dev]"

# 运行数据库迁移
alembic upgrade head
```

### 3. 启动 API 服务

```bash
# 启动 FastAPI
python -m apps.api.main

# 或使用 uvicorn
uvicorn apps.api.main:app --reload --port 8000
```

### 4. 启动 Worker

```bash
python -m apps.worker.main
```

### 5. 启动前端

```bash
cd web
npm install
npm run dev
# → http://localhost:5173
```

---

## 使用方式

### dream-code 统一接口 (推荐)

```bash
# 创建图空间
curl -X POST http://localhost:8000/v2/graph-spaces \
  -H "Content-Type: application/json" \
  -d '{"name": "my-memories"}'

# 记住信息
curl -X POST http://localhost:8000/v2/dream-code \
  -H "X-Graph-Space-Id: <your-graph-space-id>" \
  -H "Content-Type: application/json" \
  -d '{"intent": "记住：今天和小王讨论了项目架构，决定使用微服务"}'

# 搜索记忆
curl -X POST http://localhost:8000/v2/dream-code \
  -H "X-Graph-Space-Id: <your-graph-space-id>" \
  -H "Content-Type: application/json" \
  -d '{"intent": "关于项目架构我们讨论了什么"}'

# 触发梦境巩固
curl -X POST http://localhost:8000/v2/dream-code \
  -H "X-Graph-Space-Id: <your-graph-space-id>" \
  -H "Content-Type: application/json" \
  -d '{"intent": "做个梦境巩固，整理一下记忆"}'
```

### Python SDK

```python
from packages.dream_code.sdk import DreamCodeClient

async with DreamCodeClient(graph_space_id="your-gs-id") as client:
    # 流式对话
    async for event in client.stream_intent("记住：深度学习需要GPU"):
        print(f"[{event['event']}] {event['data']}")

    # 等待完整响应
    result = await client.send_intent("关于GPU你知道什么")
    print(result["answer"])
```

### Claude Code Skill

在 Claude Code 中配置 SKILL.md，直接用自然语言操作：

```
> 记住这段对话：我们讨论了...
> 关于X你知道什么？
> 做个梦境巩固
```

---

## 技术栈

| 层 | 技术 |
|---|------|
| API | FastAPI (Python 3.11+, async) |
| DB 写模型 | PostgreSQL 16 (JSONB, timestamptz, advisory lock, pgvector) |
| DB 读模型 | Neo4j 5 (图投影) |
| 任务调度 | asyncio + PG advisory lock |
| LLM | OpenAI SDK (OpenAI / Ollama / GLM) |
| Embedding | sentence-transformers |
| 前端 | React 18 + Vite + TypeScript + Tailwind |

---

## 项目结构

```
Deep-Dream2/
├── apps/
│   ├── api/                    # FastAPI 应用
│   │   ├── main.py             # 入口 + lifespan
│   │   ├── deps.py             # 依赖注入
│   │   ├── middleware/         # graph_space 上下文, 日志
│   │   └── routers/            # dream-code, episodes, search, ...
│   └── worker/
│       ├── main.py             # Worker 入口
│       ├── scheduler.py        # PG 队列 + asyncio worker 池
│       └── jobs/               # ingest, dream, patch, project, community
├── packages/
│   ├── core/
│   │   ├── domain/models.py   # Pydantic V2 领域模型
│   │   ├── pipeline/          # chunker, extractor, aligner, patch_planner
│   │   ├── scheduler/         # job_queue, commit_lock
│   │   ├── search/            # hybrid, subgraph_focus
│   │   └── streaming/sse.py
│   ├── dream_code/             # ★ 核心: dream-code 引擎
│   │   ├── engine.py           # 意图分类 + 编排
│   │   ├── planner.py          # 意图 → 工具调用序列
│   │   ├── executor.py         # 执行器
│   │   ├── tools/              # 5 个 dream-code 工具
│   │   ├── sdk.py              # Python SDK
│   │   └── skill.md            # Claude Code 协议
│   ├── dream/                  # 梦境引擎
│   │   ├── engine.py           # 策略循环
│   │   ├── tools.py            # 7 个 Dream 工具
│   │   └── strategies/
│   ├── storage/
│   │   ├── postgres/           # asyncpg 连接池 + repos
│   │   ├── neo4j/              # 图投影
│   │   └── vector/             # pgvector
│   ├── llm/                    # async LLM 客户端 + prompts
│   └── content_schema/         # Section 级 Markdown diff
├── web/                        # React 前端
│   └── src/
│       ├── pages/
│       │   ├── ChatConsole.tsx  # Claude Code 风格终端聊天
│       │   ├── GraphExplorer.tsx
│       │   ├── DreamSession.tsx
│       │   ├── PatchReview.tsx
│       │   ├── JobCenter.tsx
│       │   └── EntityTimeline.tsx
│       ├── api/client.ts       # REST + SSE 客户端
│       └── hooks/useGraphSpace.tsx
├── contracts/tools/            # 工具 JSON Schema
├── alembic/                    # 数据库迁移
├── tests/                      # 36 个单元测试
└── infra/                      # Docker Compose + Dockerfiles
```

---

## dream-code 铁律

1. **只建关系不建实体** — 梦境巩固只能创建关系，不能创建新实体
2. **必须有 reasoning** — 每个变更必须有推理过程
3. **先 between 再创建** — 先检查实体对之间是否已有关系
4. **所有变更走 Patch** — 没有直接写入，所有变更必须经过 Patch 审批
5. **版本不可变** — Entity/Relation 的每个版本是不可变的快照

---

## SSE 事件流

`POST /v2/dream-code` 返回 SSE 流，事件类型：

| 事件 | 说明 |
|------|------|
| `intent_classified` | 意图分类结果 (INGEST/SEARCH/DREAM/...) |
| `plan_generated` | 工具调用计划 |
| `tool_call_started` | 工具开始执行 |
| `tool_call_result` | 工具执行结果 |
| `thought` | 思考过程 |
| `patch_proposed` | 提议变更 |
| `answer_chunk` | 回答文本块 |
| `done` | 完成 |

---

## 前端页面

| 页面 | 路径 | 功能 |
|------|------|------|
| ChatConsole | `/` | Claude Code 风格终端聊天，dream-code 对话 |
| GraphExplorer | `/graph` | 力导向图可视化 + 搜索 + Inspector |
| DreamSession | `/dream` | 梦境策略控制台 + 实时事件流 |
| PatchReview | `/patches` | 补丁审批列表 |
| JobCenter | `/jobs` | 任务监控 + 步骤进度 |
| EntityTimeline | `/entity/:id` | 实体版本历史 |

---

## 测试

```bash
source .venv/bin/activate
pytest tests/ -v
# 36 passed
```

---

## License

MIT
