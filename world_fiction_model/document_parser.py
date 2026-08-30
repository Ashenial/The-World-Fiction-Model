"""文档解析模块"""

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field
from langchain_core.prompts import PromptTemplate  # 使用 core 库
from .ai import AIModel
from .world import WorldSetting
from .character import Character
from .style import WritingStyle

# 可以直接按 UTF-8 读取的纯文本后缀
PLAIN_TEXT_SUFFIXES = {".txt", ".md", ".markdown"}

# 单次解析允许送入大模型的最大字符数，避免超出上下文窗口
MAX_PARSE_CHARS = 6000


class RelationTriple(BaseModel):
    """从文本中抽取出的关系三元组

    它只是抽取结果，不是图谱中的边。调用方确认后再用
    `KnowledgeGraph.add_fact()` 写入，避免低质量抽取直接污染图谱。
    """

    subject: str = Field(..., description="关系主体")
    predicate: str = Field(..., description="关系类型，如 师徒 / 敌对 / 位于")
    object: str = Field(..., description="关系客体")
    evidence: str = Field("", description="原文依据，便于人工核对")


def _as_str_list(value: Any) -> List[str]:
    """把大模型返回值规范为字符串列表，兼容字符串、None 与非字符串元素"""
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _as_str_dict(value: Any) -> Dict[str, str]:
    """把大模型返回值规范为字符串字典"""
    if not isinstance(value, dict):
        return {}
    return {str(key): str(item) for key, item in value.items()}


def _as_float_dict(value: Any) -> Dict[str, float]:
    """把大模型返回值规范为 float 字典，无法转换的条目直接丢弃"""
    if not isinstance(value, dict):
        return {}

    result: Dict[str, float] = {}
    for key, item in value.items():
        try:
            result[str(key)] = float(item)
        except (TypeError, ValueError):
            continue
    return result


def _as_timeline(value: Any) -> List[Dict[str, str]]:
    """把大模型返回值规范为时间线列表，每个元素至少包含 time 与 event 两个键"""
    if not isinstance(value, (list, tuple)):
        return []

    timeline: List[Dict[str, str]] = []
    for item in value:
        if isinstance(item, dict):
            timeline.append(
                {
                    "time": str(item.get("time", "未知")),
                    "event": str(item.get("event", "无描述")),
                }
            )
        elif isinstance(item, str) and item.strip():
            timeline.append({"time": "未知", "event": item.strip()})

    return timeline


def _extract_docx_text(file_path: str) -> str:
    """提取 .docx 正文段落文本"""
    try:
        import docx  # python-docx
    except ImportError as error:
        raise ValueError(
            "解析 .docx 需要安装 python-docx，请执行: pip install python-docx"
        ) from error

    document = docx.Document(file_path)
    return "\n".join(
        paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()
    )


def extract_text(file_path: str) -> str:
    """按扩展名提取文档纯文本，使后续解析流程与文件格式无关"""
    suffix = Path(file_path).suffix.lower()

    if suffix in PLAIN_TEXT_SUFFIXES:
        return Path(file_path).read_text(encoding="utf-8")

    if suffix == ".docx":
        return _extract_docx_text(file_path)

    raise ValueError(f"不支持的文件类型: {suffix or file_path}")


class DocumentParser:
    """文档解析器"""
    
    def __init__(self, llm: AIModel, text_extractor: Optional[Callable[[str], str]] = None):
        self.llm = llm
        # 可注入的文本提取器，便于在不依赖真实文件与 python-docx 的情况下测试
        self.text_extractor = text_extractor or extract_text
        
        # 升级版世界观解析模板：加入专家角色和防幻觉机制
        self.world_template = PromptTemplate.from_template(
            """你是一位资深的网络小说世界观架构师。请从以下文本中精准提取世界观设定信息。
            
            文本：
            {text}
            
            请提取以下信息。注意：如果文本中未明确提及某项内容，请填写“未知”或空列表，绝不要凭空捏造（产生幻觉）！
            1. 世界名称 (name)
            2. 世界描述 (description) - 概括世界的整体氛围和核心特征
            3. 世界规则（rules, 字符串列表）- 包括物理法则、社会铁律等
            4. 世界历史 (history)
            5. 地理环境 (geography)
            6. 文化背景（cultures, 字符串列表）- 风土人情、宗教信仰等
            7. 魔法/科技系统 (magic_system) - 力量体系、科技水平
            8. 时间线（timeline, 列表）- 每个元素是一个对象，包含 time（时间）和 event（事件）两个键
            
            请严格以纯JSON格式输出，绝对不要包含任何Markdown代码块标记，确保键名完全匹配上述要求。
            """
        )
        
        # 升级版人物解析模板：强调只提取“主要人物”，防止信息过载
        self.character_template = PromptTemplate.from_template(
            """你是一位专业的文学角色分析师。请从以下文本中提取【主要/核心登场人物】的信息（忽略只提了一嘴的边缘路人）。
            
            文本：
            {text}
            
            请为每个核心人物提取以下信息（若原文未提及，字符串请填“未知”，数字请填0，列表/字典请留空）：
            1. 姓名 (name)
            2. 年龄 (age, 必须是纯数字)
            3. 性别 (gender)
            4. 性格描述 (personality) - 提炼其核心性格标签
            5. 背景故事 (background)
            6. 外貌描述 (appearance)
            7. 技能 (skills, 字符串列表) - 掌握的武技、魔法、专长等
            8. 与其他人物的关系 (relationships, 字典，键为人物名，值为关系描述)
            9. 目标 (goals, 字符串列表) - 人物的短期或长期动机
            10. 恐惧 (fears, 字符串列表) - 人物的软肋或心理阴影
            11. 所属世界 (world)
            12. 情绪状态 (emotions, 字典，键为情绪名，值为 0 到 1 之间的数字)
            13. 行为动机 (motivations, 字符串列表)
            14. 价值观 (values, 字符串列表)
            15. 习惯 (habits, 字符串列表)
            16. 怪癖 (quirks, 字符串列表)
            17. 重要历史事件 (history, 字符串列表)
            18. 当前状态 (current_state)
            
            请严格以纯JSON格式输出，外层必须是一个列表 [{{...}}, {{...}}]，每个元素是一个人物字典。绝对不要包含任何Markdown代码块标记。
            """
        )
        
        # 升级版风格解析模板：赋予评论家视角，提取更深度的提示词
        self.style_template = PromptTemplate.from_template(
            """你是一位权威的文学评论家与AI写作指导专家。请深度剖析以下文本的写作风格（文风）：
            
            文本：
            {text}
            
            请从以下三个维度进行专业拆解：
            1. 语言特点：词汇的丰富度（如华丽、质朴）、句子的节奏感、修辞手法的偏好。
            2. 叙事结构：视角（如第一人称、全知全能）、长短句的交替、情节推进的节奏。
            3. 描写侧重：是重心理剖析，还是重动作分镜？是白描还是繁复的细节堆砌？
            
            基于以上分析，请为另一个AI写作助手生成一段极其详细的【模仿写作指导提示词】。
            这段提示词需要直接指导AI如何模仿该文本的风格进行创作。
            
            输出要求：
            请直接输出指导提示词的内容，不需要包含分析过程和其他废话。
            必须以“请以以下风格进行小说创作：”作为开头。
            """
        )
        
        # 关系抽取模板：把文本中隐含的实体关系显式化，供知识图谱使用
        self.relation_template = PromptTemplate.from_template(
            """你是一位专业的小说结构化信息提取专家。请从以下文本中提取实体之间的关系三元组。
            
            文本：
            {text}
            
            提取要求：
            1. 每个三元组是一个对象，包含四个键：subject（主体）、predicate（关系）、object（客体）、evidence（原文依据）
            2. 主体与客体请使用具体的姓名、地名或事件名，不要使用代词
            3. 关系请使用简短的动词或名词，例如：师徒、敌对、同门、位于、参与、持有
            4. 只提取文本中明确表达的关系，不要推测，也不要补充原文没有的信息
            5. evidence 填写原文中最能证明该关系的短句，不超过 30 字
            6. 最多提取 30 个三元组，按重要程度排序
            
            请严格输出一个 JSON 列表，形如 [{{"subject": "林越", "predicate": "师徒", "object": "玄机子", "evidence": "林越拜玄机子为师"}}]。
            绝对不要包含任何Markdown代码块标记。
            """
        )

    def _clean_json_string(self, text: str) -> str:
        """清理 LLM 返回的 JSON 字符串，移除可能存在的 Markdown 标记 (核心防崩机制)"""
        if not text:
            return ""
        
        text = str(text).strip()
        # 动态拼接正则规则以防止解析器截断
        # 匹配开头的 ```json 或 ``` 
        text = re.sub(r'^' + '`'*3 + r'(?:json)?\s*', '', text, flags=re.IGNORECASE)
        # 匹配结尾的 ```
        text = re.sub(r'\s*' + '`'*3 + r'$', '', text)
        return text.strip()
    
    def parse_world(self, text: str) -> Optional[WorldSetting]:
        """解析世界观"""
        response = ""
        try:
            # 现代模型支持更大的上下文，放宽到 6000 字符
            prompt = self.world_template.format(text=text[:MAX_PARSE_CHARS])  
            response = self.llm.generate(prompt)
            
            # 容错：防止模型触发安全拦截返回 None
            if not response:
                raise ValueError("模型返回了空值 (可能触发了API的敏感词安全拦截)。")
            
            # 清理并解析JSON响应
            clean_json = self._clean_json_string(response)
            if not clean_json:
                raise ValueError("JSON 清理后为空字符串。")
                
            world_data = json.loads(clean_json)
            
            # 创建WorldSetting实例
            world = WorldSetting(
                name=world_data.get("name", "未知世界"),
                description=world_data.get("description", "无描述"),
                rules=_as_str_list(world_data.get("rules")),
                history=world_data.get("history", ""),
                geography=world_data.get("geography", ""),
                cultures=_as_str_list(world_data.get("cultures")),
                magic_system=world_data.get("magic_system", ""),
                timeline=_as_timeline(world_data.get("timeline")),
            )
            
            return world
        except json.JSONDecodeError as e:
            print(f"世界观 JSON 解析失败: {str(e)}\n模型原始返回: {response}")
            return None
        except Exception as e:
            print(f"解析世界观失败: {str(e)}")
            return None
    
    def parse_characters(self, text: str) -> List[Character]:
        """解析人物"""
        response = ""
        try:
            prompt = self.character_template.format(text=text[:MAX_PARSE_CHARS])
            response = self.llm.generate(prompt)
            
            # 容错：防止模型触发安全拦截返回 None
            if not response:
                raise ValueError("模型返回了空值 (可能触发了API的敏感词安全拦截)。")
            
            # 清理并解析JSON响应
            clean_json = self._clean_json_string(response)
            if not clean_json:
                raise ValueError("JSON 清理后为空字符串。")
                
            characters_data = json.loads(clean_json)
            
            if not isinstance(characters_data, list):
                print("人物解析失败：模型返回的不是一个列表结构")
                return []
            
            # 创建Character实例列表
            characters = []
            for char_data in characters_data:
                # 兼容处理大模型可能输出的字符串型数字 (如 "18")
                age_raw = char_data.get("age", 0)
                try:
                    age = int(age_raw)
                except (ValueError, TypeError):
                    age = 0
                
                character = Character(
                    name=char_data.get("name", "未知人物"),
                    age=age,
                    gender=char_data.get("gender", "未知"),
                    personality=char_data.get("personality", "无"),
                    background=char_data.get("background", "无"),
                    appearance=char_data.get("appearance", "无"),
                    skills=_as_str_list(char_data.get("skills")),
                    relationships=_as_str_dict(char_data.get("relationships")),
                    goals=_as_str_list(char_data.get("goals")),
                    fears=_as_str_list(char_data.get("fears")),
                    world=char_data.get("world", "未知世界"),
                    emotions=_as_float_dict(char_data.get("emotions")),
                    motivations=_as_str_list(char_data.get("motivations")),
                    values=_as_str_list(char_data.get("values")),
                    habits=_as_str_list(char_data.get("habits")),
                    quirks=_as_str_list(char_data.get("quirks")),
                    history=_as_str_list(char_data.get("history")),
                    current_state=char_data.get("current_state", "") or "",
                )
                characters.append(character)
            
            return characters
        except json.JSONDecodeError as e:
            print(f"人物 JSON 解析失败: {str(e)}\n模型原始返回: {response}")
            return []
        except Exception as e:
            print(f"解析人物失败: {str(e)}")
            return []
    
    def parse_style(self, text: str, style_name: str) -> Optional[WritingStyle]:
        """解析写作风格"""
        try:
            prompt = self.style_template.format(text=text[:MAX_PARSE_CHARS])
            response = self.llm.generate(prompt)
            
            # 容错：防止模型触发安全拦截返回 None
            if not response:
                raise ValueError("模型返回了空值 (可能触发了API的敏感词安全拦截)。")
            
            # 创建WritingStyle实例
            style = WritingStyle(
                name=style_name,
                description=f"从文档中提取的深度解析风格",
                prompt_template=str(response).strip()
            )
            
            return style
        except Exception as e:
            print(f"解析风格失败: {str(e)}")
            return None
    
    def parse_relations(self, text: str, max_relations: int = 30) -> List[RelationTriple]:
        """抽取文本中的关系三元组
        
        返回抽取结果而非直接写入图谱，由调用方决定是否落库。这样可以在
        UI 上先展示给用户确认，避免低质量抽取污染图谱。
        """
        response = ""
        try:
            prompt = self.relation_template.format(text=text[:MAX_PARSE_CHARS])
            response = self.llm.generate(prompt)
            
            # 容错：防止模型触发安全拦截返回 None
            if not response:
                raise ValueError("模型返回了空值 (可能触发了API的敏感词安全拦截)。")
            
            clean_json = self._clean_json_string(response)
            if not clean_json:
                raise ValueError("JSON 清理后为空字符串。")
                
            relations_data = json.loads(clean_json)
            
            if not isinstance(relations_data, list):
                print("关系解析失败：模型返回的不是一个列表结构")
                return []
            
            triples: List[RelationTriple] = []
            for item in relations_data[:max_relations]:
                if not isinstance(item, dict):
                    continue
                
                triple = RelationTriple(
                    subject=str(item.get("subject", "")).strip(),
                    predicate=str(item.get("predicate", "")).strip(),
                    object=str(item.get("object", "")).strip(),
                    evidence=str(item.get("evidence", "")).strip(),
                )
                
                # 主体、关系、客体三者缺一不可，evidence 允许为空
                if triple.subject and triple.predicate and triple.object:
                    triples.append(triple)
            
            return triples
        except json.JSONDecodeError as e:
            print(f"关系 JSON 解析失败: {str(e)}\n模型原始返回: {response}")
            return []
        except Exception as e:
            print(f"解析关系失败: {str(e)}")
            return []
    
    def parse_document(self, text: str, style_name: str = "document_style") -> Tuple[Optional[WorldSetting], List[Character], Optional[WritingStyle]]:
        """解析文档，返回世界观、人物和风格"""
        world = self.parse_world(text)
        characters = self.parse_characters(text)
        style = self.parse_style(text, style_name)
        
        return world, characters, style
    
    def parse_file(self, file_path: str, style_name: str = "document_style") -> Tuple[Optional[WorldSetting], List[Character], Optional[WritingStyle]]:
        """从文件中解析文档"""
        try:
            text = self.text_extractor(file_path)
        except Exception as e:
            print(f"读取文件失败: {str(e)}")
            return None, [], None

        return self.parse_document(text, style_name)
