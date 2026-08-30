# 世界小说模型 - 当前项目状态

更新时间：2026-08-30

## 一句话结论

项目已经恢复到“可以继续开发”的状态，但这个结论目前只建立在离线核心逻辑和测试基线上，不包括真实第三方 AI 服务的可用性保证。

## 已验证内容

本轮已验证的内容：

- `pytest -q` 可以直接运行
- 共 `45` 条测试全部通过
- 世界管理模块可用
- 人物管理模块可用
- 记忆系统核心接口可用
- 项目导入导出与本地存档可用
- 文档解析的结构化解析与容错可用（使用测试替身）

## 本轮做过的基线修复

### 测试基线

- 修复了 `pytest -q` 的导入路径问题
- 去掉了测试对真实本地模型下载的依赖
- 去掉了测试对真实向量模型下载的依赖
- 为测试补了轻量测试替身

### 代码基线

- 为 `MemorySystem` 增加了可注入的向量库接口，便于测试隔离
- 将 `CharacterManager.update_character()` 改为不可变更新风格
- 修复了 `WorldManager.update_world()` 的 Pydantic 访问方式
- 修正了 `StorageManager.save_project()` 的返回语义

### 文档基线

- 重写 `README.md`
- 重写 `USAGE_GUIDE.md`
- 重写本状态文档，去掉原先不可信的阶段性描述

## 2026-08-30 本轮修复

### 依赖基线

- `requirements.txt` 移除未使用的 `langchain-google-genai`
- 补上 `ai.py` 实际依赖的 `google-genai`
- 补上 docx 解析需要的 `python-docx`

### 文档解析模块

- 新增 `extract_text()`：按扩展名分派 `.txt` / `.md` / `.docx`，不支持的类型直接报错
- `DocumentParser` 新增可注入的 `text_extractor`，解析逻辑不再依赖真实文件系统
- 补齐缺失字段：世界的 `timeline`；人物的 `emotions` / `motivations` / `values` / `habits` / `quirks` / `history` / `current_state`
- 新增字段规范化函数，容忍大模型返回字符串、None 或类型错误的字段
- 修复 `parse_world` / `parse_characters` 中 `response` 未初始化导致的二次异常

### 测试基线

- `tests/test_doubles.py` 新增 `ScriptedModel`，可按提示词关键词返回预设响应
- 新增 `tests/test_document_parser.py`，共 18 条离线测试

## 当前可信的工程判断

### 可以信任

- 仓库基础结构
- 核心数据模型
- 离线单元测试结果
- JSON 存档流程

### 不能直接信任

- 在线模型一定可用
- 本地 HuggingFace 模型在任何环境都能立即跑通
- 文档解析导入的真实质量
- Streamlit 页面交互没有回归问题

## 当前已知限制

- 没有 CI
- 没有 lint 基线
- 没有类型检查基线
- 没有 E2E 测试
- `app.py` 仍偏大，包含较多界面与流程控制逻辑，`tests/test_app.py` 只是源码正则扫描
- 记忆库是进程内 Chroma，没有持久化目录
- `MemorySystem.check_consistency()` 只回显记忆，不做冲突判定
- `prune_memories()` 依赖向量库返回顺序，"保留最近 N 条"的语义不可靠

## 关于是否需要重构

当前判断：

- 不需要先做大规模目录重组
- 需要继续做小范围、收益明确的重构

优先级较高的重构方向：

1. 把 `app.py` 中与界面无关的流程逻辑继续提取出去
2. 为 `document_parser.py` 增加可注入依赖和离线测试
3. 明确在线能力与离线能力的边界

不建议现在就做的事情：

- 重写整套 UI
- 推翻现有模块重新分层
- 在没有更多测试之前做大规模文件迁移

## 下一步建议

建议按这个顺序继续：

1. 给 `app.py` 做可测试性拆分，用真实的行为测试替换源码扫描测试
2. 加入 `ruff` / `pyright` / CI
3. 重做 `check_consistency()`，并让 `prune_memories()` 使用显式的时间或序号排序
4. 再决定是否继续做更大的结构优化
