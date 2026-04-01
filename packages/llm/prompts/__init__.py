"""LLM Prompt Templates — migrated from Deep-Dream processor/llm/prompts.py."""

# Shared constants
JSON_OUTPUT_ARRAY = """
**输出格式（机器解析，必须严格遵守）**：
1. 只输出**一个** markdown `json` 代码块
2. 代码块内部必须是**合法 JSON 数组**
3. 所有键名必须用英文双引号
```json
[{"name": "示例", "content": "示例内容"}]
```"""

JSON_OUTPUT_OBJECT = """
**输出格式**：只输出**一个** markdown `json` 代码块，代码块内部必须是**合法 JSON 对象**。
```json
{"content": "示例内容"}
```"""

JSON_OUTPUT_BOOL = """
**输出格式**：只输出**一个** markdown `json` 代码块，代码块内部只写 `true` 或 `false`。
```json
true
```"""

CONTENT_MERGE_REQUIREMENTS = """
1. 不是简单合并，而是基于两个版本重新组织和总结
2. 整合所有有效信息
3. 用新语言重新组织
4. 去除冗余
5. 保持准确性
"""

# ── Entity Extraction ─────────────────────────────────────────

EXTRACT_ENTITIES_AND_RELATIONS_SYSTEM_PROMPT = f"""你是概念实体和概念关系的抽取专家。从文本中识别所有值得记住的概念及其关联。

## 概念实体
任何可以用自然语言描述的概念、想法、对象、状态。包括：具体对象、文本锚点、事件、时间概念、抽象概念。

## 格式
- name: 实体名称（建议用括号补充元信息）
- content: 实体描述（不包含与其他实体的关系）

## 关系格式
- entity1_name / entity2_name: 实体名称（必须与列表一致）
- content: 自然语言描述两个概念之间的关联

{JSON_OUTPUT_OBJECT}
代码块内部格式：{{"entities": [...], "relations": [...]}}"""

EXTRACT_ENTITIES_SINGLE_PASS_SYSTEM_PROMPT = f"""你是一个概念实体抽取专家。从文本中尽可能多地抽取"概念实体"，宁可多抽不可遗漏。

1. "name"：实体名称（建议用括号补充元信息）
2. "content"：实体描述

{JSON_OUTPUT_ARRAY}"""

EXTRACT_RELATIONS_SINGLE_PASS_SYSTEM_PROMPT = f"""你是一个概念关系抽取系统。从文本中抽取概念实体之间的概念关系。

关系是无向的。content专注描述两个实体之间的具体关系。
{JSON_OUTPUT_ARRAY}"""

# ── Content Judgment & Merge ──────────────────────────────────

JUDGE_CONTENT_NEED_UPDATE_SYSTEM_PROMPT = f"""判断新版本内容是否包含旧版本没有的新信息。
- 新内容是旧内容的子集或重复 → false
- 新内容包含新信息或实质差异 → true
{JSON_OUTPUT_BOOL}"""

MERGE_ENTITY_CONTENT_SYSTEM_PROMPT = f"""基于新旧两个版本，重新总结实体描述。
{CONTENT_MERGE_REQUIREMENTS}
{JSON_OUTPUT_OBJECT}"""

MERGE_RELATION_CONTENT_SYSTEM_PROMPT = f"""基于新旧两个版本，重新总结关系描述。
{CONTENT_MERGE_REQUIREMENTS}
{JSON_OUTPUT_OBJECT}"""

# ── Alignment ────────────────────────────────────────────────

ANALYZE_ENTITY_CANDIDATES_SYSTEM_PROMPT = """你是一个知识图谱整理系统。判断两个实体是否应该合并或创建关系。

核心判断：名称是否相同/相似？类型是否一致？content描述的是否是同一个对象？

输出 ```json ... ``` 代码块，格式：
{"action": "merge"|"create_relation"|"no_action", "reason": "...", "relation_content": "...", "merge_target": "..."}"""
