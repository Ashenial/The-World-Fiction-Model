"""AI模型抽象层"""

from abc import ABC, abstractmethod
from typing import Optional, Any
# 最新版厂商集成包
from langchain_openai import ChatOpenAI
from langchain_huggingface import HuggingFacePipeline
# 引入最新的 Google GenAI 官方 SDK
from google import genai
from google.genai import types
from .config import settings


class AIModel(ABC):
    """AI模型抽象基类"""
    
    @abstractmethod
    def generate(self, prompt: str) -> str:
        """生成文本"""
        pass


class OpenAIModel(AIModel):
    """OpenAI模型实现"""
    
    def __init__(self, model_name: str = None, api_key: str = None):
        self.model_name = model_name or settings.openai_model
        self.api_key = api_key or settings.openai_api_key
        
        # 添加了 temperature 参数以便于控制生成质量
        self.llm = ChatOpenAI(
            api_key=self.api_key,
            model=self.model_name,
            temperature=0.7 
        )
    
    def generate(self, prompt: str) -> str:
        """生成文本"""
        # invoke 是目前 LangChain 最标准的调用方式
        response = self.llm.invoke(prompt)
        return response.content


class GoogleModel(AIModel):
    """Google Gemini模型实现 (使用官方 google-genai SDK)"""
    
    # 根据官方文档，目前最新主推的免费模型为 gemini-2.5-flash 或 gemini-1.5-flash
    def __init__(self, model_name: str = "gemini-2.5-flash", api_key: str = None):
        self.model_name = model_name
        self.api_key = api_key
        
        # 按照新版官方文档规范初始化 Client
        # 如果传入了 api_key 则显式配置，否则它会自动从环境变量 GEMINI_API_KEY 中获取
        if self.api_key:
            self.client = genai.Client(api_key=self.api_key)
        else:
            self.client = genai.Client()
    
    def generate(self, prompt: str) -> str:
        """生成文本"""
        try:
            # 按照新版官方文档格式发起 generate_content 请求
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                # 使用 types 传入额外的配置参数（如温度）
                config=types.GenerateContentConfig(
                    temperature=0.7
                )
            )
            return response.text
        except Exception as e:
            return f"生成失败: {str(e)}"


class LocalModel(AIModel):
    """本地模型实现 (已重构为 LangChain 原生组件)"""
    
    def __init__(self, model_name: str = "gpt2"):
        self.model_name = model_name
        try:
            from transformers import pipeline
            
            # 使用 transformers 的 pipeline，并将其包装进 LangChain 的组件中
            pipe = pipeline(
                "text-generation", 
                model=model_name, 
                max_new_tokens=500,
                # pad_token_id 消除 gpt2 的常见警告
                pad_token_id=50256 
            )
            self.llm = HuggingFacePipeline(pipeline=pipe)
            self.available = True
        except Exception as e:
            print(f"加载本地模型失败: {e}")
            self.available = False
    
    def generate(self, prompt: str) -> str:
        """生成文本"""
        if not self.available:
            return "本地模型不可用，请检查依赖是否安装"
        
        try:
            # 统一使用 LangChain 的 invoke 方法，代码更简洁
            return self.llm.invoke(prompt)
        except Exception as e:
            return f"生成失败: {str(e)}"


class ModelFactory:
    """模型工厂"""
    
    @staticmethod
    def create_model(model_type: str = "openai", **kwargs) -> AIModel:
        """创建模型实例"""
        if model_type == "openai":
            return OpenAIModel(**kwargs)
        elif model_type == "local":
            return LocalModel(**kwargs)
        elif model_type == "google":  
            return GoogleModel(**kwargs)
        else:
            raise ValueError(f"不支持的模型类型: {model_type}")