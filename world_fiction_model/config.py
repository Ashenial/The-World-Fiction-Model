"""配置管理模块"""

import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    """应用配置"""
    # OpenAI配置
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    # 升级：使用当前推荐的 gpt-4o-mini 替代已过时的 gpt-3.5-turbo
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    # 新增：为后续的向量检索系统预设最新的 Embedding 模型
    openai_embedding_model: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    
    # LangSmith 追踪配置 (新版 LangChain 开发的最佳实践，用于可视化调试 Agent)
    langchain_tracing_v2: str = os.getenv("LANGCHAIN_TRACING_V2", "false")
    langchain_api_key: str = os.getenv("LANGCHAIN_API_KEY", "")
    langchain_project: str = os.getenv("LANGCHAIN_PROJECT", "world_fiction_model")
    
    # 应用配置
    app_name: str = "世界小说模型"
    app_version: str = "1.0.0"
    
    # 记忆/检索系统配置
    memory_k: int = 5
    memory_collection: str = "fiction_memories"
    
    # 情节生成配置
    plot_max_tokens: int = 2000
    scene_max_tokens: int = 1500
    
    # 风格配置
    default_style: str = "standard"
    
    # 升级：Pydantic v2 推荐的配置加载方式，替代旧的 class Config
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # 允许 .env 中存在其他未定义的变量而不报错
    )


# 创建全局配置实例
settings = Settings()