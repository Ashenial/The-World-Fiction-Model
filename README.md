# 世界小说模型 (World Fiction Model)

一个基于 Streamlit 的小说创作辅助工具，用来管理世界观、人物、记忆、情节和写作风格。

## 当前状态

截至 2026-05-13，这个仓库已经做过一轮基线恢复，当前可确认的状态如下：

- `Streamlit` 应用可以启动。
- 自动化测试可以直接通过 `pytest -q` 运行。
- 当前离线测试共 `26` 条，全部通过。
- 已验证的离线范围包括：世界管理、人物管理、记忆系统、项目存档导入导出。

还没有被这轮离线测试覆盖的部分：

- `OpenAI` / `Google Gemini` 的真实在线调用
- 本地 HuggingFace 文本模型的真实生成质量
- 文档解析导入的真实 LLM 提取效果
- 浏览器级 E2E 流程

## 已实现能力

- 世界设定的创建、更新、查看摘要
- 人物创建、更新、人物摘要、人物 Agent 包装
- 基于向量库接口的记忆添加、检索、清理、裁剪
- 写作风格管理与从文本学习风格
- 项目 JSON 导出、导入、本地保存与加载
- Streamlit 多页面界面

## 运行要求

- Python 3.10+
- `pip install -r requirements.txt`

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
  memory.py
  plot.py
  storage.py
  style.py
  world.py
tests/
  conftest.py
  test_character.py
  test_doubles.py
  test_memory.py
  test_storage.py
  test_world.py
```

## 当前已知限制

- 没有持续集成配置，测试需要本地手动运行。
- 还没有类型检查与 lint 基线。
- `document_parser.py` 仍依赖真实 LLM 输出，当前没有可靠的离线测试覆盖。
- UI 层还没有自动化 E2E 测试。

## 建议的下一步

如果继续开发，建议按这个顺序推进：

1. 为 `document_parser.py` 和 `app.py` 补可测试边界。
2. 增加类型检查和 lint 基线。
3. 再考虑 UI 和模块结构层面的进一步重构。
