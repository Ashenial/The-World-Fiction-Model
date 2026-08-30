# 世界小说模型 (World Fiction Model)

一个基于 Streamlit 的小说创作辅助工具，用来管理世界观、人物、记忆、情节和写作风格。

## 当前状态

截至 2026-05-13，这个仓库已经做过一轮基线恢复，当前可确认的状态如下：

- `Streamlit` 应用可以启动。
- 自动化测试可以直接通过 `pytest -q` 运行。
- 当前离线测试共 `98` 条，全部通过。
- 已验证的离线范围包括：世界管理、人物管理、记忆系统、项目存档导入导出、文档解析（使用测试替身）、知识图谱（纯离线）。

还没有被这轮离线测试覆盖的部分：

- `OpenAI` / `Google Gemini` 的真实在线调用
- 本地 HuggingFace 文本模型的真实生成质量
- 文档解析在真实大模型下的提取质量（离线只验证结构化解析与容错，不验证内容正确性）
- 浏览器级 E2E 流程

## 已实现能力

- 世界设定的创建、更新、查看摘要
- 人物创建、更新、人物摘要、人物 Agent 包装
- 基于向量库接口的记忆添加、检索、清理、裁剪
- 写作风格管理与从文本学习风格
- 文档解析导入（`.txt` / `.md` / `.docx`），自动提取世界观、人物与写作风格
- 知识图谱：实体与关系的维护、多跳查询、最短路径，随 JSON 存档一并持久化
- 文档解析后自动把世界与人物同步进图谱，可选让 AI 抽取关系三元组
- 项目 JSON 导出、导入、本地保存与加载
- Streamlit 多页面界面

## 运行要求

- Python 3.10+
- `pip install -r requirements.txt`

其中与功能直接相关的两个依赖：

- `google-genai`：`ai.py` 通过官方 SDK 调用 Gemini，不走 LangChain 封装。
- `python-docx`：解析 `.docx` 文档时使用，不解析 docx 可以不装。

如果使用在线模型，还需要环境变量：

```env
OPENAI_API_KEY=your_openai_key
GOOGLE_API_KEY=your_google_key
```

可选环境变量：

```env
OPENAI_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

## 启动应用

```bash
streamlit run app.py
```

默认界面支持三类模型路径：

- `Google Gemini`
- `OpenAI`
- `本地模型`

注意：

- 选择 `OpenAI` 或 `Google Gemini` 时，需要对应的 API Key。
- 选择本地文本模型或本地向量模型时，首次运行通常会下载 HuggingFace 模型文件；这不是完全离线零下载方案。

## 运行测试

```bash
pytest -q
```

也可以使用：

```bash
python -m pytest -q
```

当前测试策略说明：

- 单元测试默认使用测试替身，不依赖真实 OpenAI、Gemini、HuggingFace 下载或 Chroma 远程行为。
- 这意味着测试结果可以作为“代码基线是否健康”的判断依据，但不等于外部 AI 服务一定可用。

## 项目结构

```text
app.py
world_fiction_model/
  ai.py
  character.py
  config.py
  document_parser.py
  knowledge_graph.py
  memory.py
  plot.py
  storage.py
  style.py
  world.py
tests/
  conftest.py
  test_character.py
  test_document_parser.py
  test_doubles.py
  test_knowledge_graph.py
  test_memory.py
  test_storage.py
  test_world.py
```

## 当前已知限制

- 没有持续集成配置，测试需要本地手动运行。
- 还没有类型检查与 lint 基线。
- `app.py` 仍是 500 行以上的单体脚本，界面流程没有自动化测试，只有一条源码扫描测试。
- 记忆库是进程内 Chroma，没有持久化目录，重启后需要从 JSON 存档恢复。
- UI 层还没有自动化 E2E 测试。
- `MemorySystem.check_consistency()` 目前只回显相关记忆，不做真正的冲突判定。

## 建议的下一步

如果继续开发，建议按这个顺序推进：

1. 让 LLM 从文本中自动抽取三元组并写入图谱，复用 `KnowledgeGraph.add_fact()`。
2. 混合检索：向量召回 + 图谱邻居扩展，让情节生成看到结构化事实。
3. 用图谱重写 `MemorySystem.check_consistency()`，给出真正的冲突判定。
4. 把 `app.py` 中的表单解析与页面流程抽成可测试的纯函数。
5. 增加类型检查和 lint 基线（`ruff` / `pyright` / CI）。
