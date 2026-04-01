# Deep-Dream2 — Claude Code Skill

## 概述

Deep-Dream2 是一个以 dream-code 为核心的长期记忆服务。通过 `/v2/dream-code` 统一接口，你可以存储记忆、搜索知识、触发梦境巩固、管理知识图谱。

## 连接方式

```
API Base URL: http://localhost:8000
Graph Space: 通过 X-Graph-Space-Id 头指定工作空间
```

## 核心端点

### 统一意图接口 (推荐)

```
POST /v2/dream-code
Headers: X-Graph-Space-Id: <uuid>
Content-Type: application/json

{
  "intent": "记住这段对话：我们讨论了...",
  "graph_space_id": "uuid",
  "context": {}
}
```

响应为 SSE 流，事件类型：
- `intent_classified` — 意图分类结果
- `plan_generated` — 执行计划
- `tool_call_started` — 工具调用开始
- `tool_call_result` — 工具调用结果
- `answer_chunk` — 回答文本块
- `patch_proposed` — 提议的变更
- `done` — 完成

### 图空间管理

```
POST /v2/graph-spaces          # 创建图空间
GET  /v2/graph-spaces          # 列出图空间
GET  /v2/graph-spaces/{id}     # 获取图空间
```

### 记忆摄取

```
POST /v2/episodes:ingest       # 摄取内容 → 创建 job
```

### 搜索

```
POST /v2/search                # 混合搜索 (BM25 + 向量 + RRF)
POST /v2/subgraph:focus        # 子图提取
```

### 概念/实体

```
GET  /v2/concepts              # 列出概念
GET  /v2/concepts/{id}         # 获取概念详情
GET  /v2/concepts/{id}/versions # 版本历史
```

### 补丁审批

```
GET  /v2/patches               # 列出补丁
POST /v2/patches/{id}:approve  # 批准
POST /v2/patches/{id}:apply    # 应用
```

### 梦境

```
POST /v2/dream-sessions:start  # 开始梦境会话
GET  /v2/dream-sessions/{id}   # 查看会话
GET  /v2/dream-sessions/{id}/proposals # 查看提案
```

### 任务

```
GET  /v2/jobs                  # 列出任务
GET  /v2/jobs/{id}             # 任务状态
GET  /v2/jobs/{id}/events      # SSE 事件流
```

## 铁律

1. **只建关系不建实体**: 梦境巩固只能创建关系，不能创建新实体
2. **必须有 reasoning**: 每个变更必须有推理过程
3. **先 between 再创建**: 先检查现有实体对之间是否已有关系
4. **所有变更走 Patch**: 没有直接写入，所有变更必须经过 Patch 审批
5. **版本不可变**: Entity/Relation 的每个版本是不可变的快照

## 使用示例

### 记住信息
```bash
curl -X POST http://localhost:8000/v2/dream-code \
  -H "X-Graph-Space-Id: YOUR-GS-ID" \
  -H "Content-Type: application/json" \
  -d '{"intent": "记住：今天和小王讨论了项目架构，决定使用微服务"}'
```

### 搜索记忆
```bash
curl -X POST http://localhost:8000/v2/dream-code \
  -H "X-Graph-Space-Id: YOUR-GS-ID" \
  -H "Content-Type: application/json" \
  -d '{"intent": "关于项目架构我们讨论了什么"}'
```

### 触发梦境巩固
```bash
curl -X POST http://localhost:8000/v2/dream-code \
  -H "X-Graph-Space-Id: YOUR-GS-ID" \
  -H "Content-Type: application/json" \
  -d '{"intent": "做个梦境巩固，整理一下记忆"}'
```
