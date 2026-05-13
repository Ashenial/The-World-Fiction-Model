"""风格定制模块"""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from langchain_core.prompts import PromptTemplate
from .config import settings
from .ai import AIModel


class WritingStyle(BaseModel):
    """写作风格模型 (已升级为 Pydantic 模型以支持持久化存储)"""
    name: str = Field(..., description="风格名称")
    description: str = Field(..., description="风格描述")
    prompt_template: str = Field(..., description="用于指导AI的风格提示词")


class StyleManager:
    """风格管理器"""
    
    def __init__(self, llm: Optional[AIModel] = None):
        # 升级：注入大模型实例，用于真正的文本风格学习
        self.llm = llm
        self.styles: Dict[str, WritingStyle] = self._load_default_styles()
        
        # 升级：使用原生的 PromptTemplate 构建风格提取模板
        self.learn_prompt = PromptTemplate.from_template(
            """请深入分析以下文本的写作风格，并生成一个用于指导AI模仿该风格的详细提示词。
            
            文本示例：
            {text}
            
            请生成一个详细的写作指导，必须包括以下方面：
            1. 语言特点（如：词汇丰富度、句子长度、语气、修辞偏好）
            2. 句式结构（如：偏好长短句结合、倒装句、感叹句等）
            3. 描写方式（如：重心理描写、重动作描写、白描手法等）
            
            请直接输出用于指导AI的最终提示词（Prompt），不要包含任何其他解释性废话。
            请务必以“请以以下风格写作：”开头。"""
        )
    
    def _load_default_styles(self) -> Dict[str, WritingStyle]:
        """加载默认风格"""
        return {
            "standard": WritingStyle(
                name="standard",
                description="平衡、自然的标准写作风格",
                prompt_template="请以平衡、自然的标准风格写作，保持语言流畅，情节连贯，适合大多数小说类型。"
            ),
            "literary": WritingStyle(
                name="literary",
                description="优美、富有诗意的文艺风格",
                prompt_template="请以优美、富有诗意的文艺风格写作，注重语言的美感和表现力，使用丰富的修辞手法和细腻的描写。"
            ),
            "precise": WritingStyle(
                name="precise",
                description="严谨、精确的写作风格",
                prompt_template="请以严谨、精确的风格写作，注重细节描写和逻辑连贯性，语言简洁明了，信息传递准确。"
            )
        }
    
    def add_style(self, style: WritingStyle) -> str:
        """添加风格"""
        self.styles[style.name] = style
        return f"风格 '{style.name}' 添加成功"
    
    def get_style(self, style_name: str) -> Optional[WritingStyle]:
        """获取风格"""
        return self.styles.get(style_name)
    
    def list_styles(self) -> List[str]:
        """列出所有风格"""
        return list(self.styles.keys())
    
    def get_style_description(self, style_name: str) -> str:
        """获取风格描述"""
        style = self.get_style(style_name)
        if style:
            return style.description
        return "风格不存在"
    
    def get_style_prompt(self, style_name: str) -> str:
        """获取风格提示词"""
        style = self.get_style(style_name)
        if style:
            return style.prompt_template
        return self.get_style("standard").prompt_template
    
    def learn_style_from_text(self, style_name: str, text: str, description: str = "") -> str:
        """从文本中学习风格"""
        # 升级：如果配置了 LLM，则真正调用大语言模型提取风格 Prompt
        if self.llm:
            # 限制传入文本长度，避免超出上下文窗口
            safe_text = text[:3000]
            prompt = self.learn_prompt.format(text=safe_text)
            try:
                style_prompt = self.llm.generate(prompt)
            except Exception as e:
                return f"大模型提取风格失败: {str(e)}"
        else:
            # 降级：若未配置 LLM，则回退为基础拼接
            style_prompt = f"请模仿以下风格写作：{description}\n文本特点：{text[:200]}..."
        
        # 创建新风格
        new_style = WritingStyle(
            name=style_name,
            description=description or f"从文本深度学习的风格: {style_name}",
            prompt_template=style_prompt.strip()
        )
        
        # 添加到风格列表
        self.add_style(new_style)
        return f"风格 '{style_name}' 已从文本中学习成功"
    
    def learn_style_from_file(self, style_name: str, file_path: str, description: str = "") -> str:
        """从文件中学习风格"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            return self.learn_style_from_text(style_name, text, description)
        except Exception as e:
            return f"从文件学习风格失败：{str(e)}"