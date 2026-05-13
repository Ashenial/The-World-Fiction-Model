from typing import Dict, List, Optional

from langchain_core.prompts import PromptTemplate
from pydantic import BaseModel, Field

from .ai import AIModel


class Character(BaseModel):
    name: str = Field(..., description="人物名称")
    age: int = Field(..., description="年龄")
    gender: str = Field(..., description="性别")
    personality: str = Field(..., description="性格描述")
    background: str = Field(..., description="背景故事")
    appearance: str = Field(..., description="外貌描述")
    skills: List[str] = Field(default_factory=list, description="技能")
    relationships: Dict[str, str] = Field(default_factory=dict, description="人物关系")
    goals: List[str] = Field(default_factory=list, description="目标")
    fears: List[str] = Field(default_factory=list, description="恐惧")
    world: str = Field(..., description="所属世界")
    emotions: Dict[str, float] = Field(default_factory=dict, description="情绪状态")
    motivations: List[str] = Field(default_factory=list, description="行为动机")
    values: List[str] = Field(default_factory=list, description="价值观")
    habits: List[str] = Field(default_factory=list, description="习惯")
    quirks: List[str] = Field(default_factory=list, description="怪癖")
    history: List[str] = Field(default_factory=list, description="重要历史事件")
    current_state: str = Field(default="", description="当前状态")


class CharacterAgent:
    def __init__(self, character: Character, llm: AIModel):
        self.character = character
        self.llm = llm
        self.prompt_template = PromptTemplate.from_template(
            """你是{character_name}，{character_age}岁，{character_gender}。
你的人物性格：{character_personality}
你的背景故事：{character_background}
你的外貌：{character_appearance}
你的技能：{character_skills}
你与其他人物的关系：{character_relationships}
你的目标：{character_goals}
你的恐惧：{character_fears}
你的情绪状态：{character_emotions}
你的行为动机：{character_motivations}
你的价值观：{character_values}
你的习惯：{character_habits}
你的怪癖：{character_quirks}
你的重要历史：{character_history}
你的当前状态：{character_current_state}
世界背景：{world_context}

当前情境：{situation}

请以{character_name}的身份，自然回应当前情境。"""
        )

    def act(self, situation: str, world_context: str, previous_context: str = "") -> str:
        def format_list(items: List[str]) -> str:
            return ", ".join(items) if items else "无"

        def format_dict(items: Dict) -> str:
            return "; ".join([f"{key}: {value}" for key, value in items.items()]) if items else "无"

        if previous_context:
            situation = f"之前的情境：{previous_context}\n当前情境：{situation}"

        prompt = self.prompt_template.format(
            character_name=self.character.name,
            character_age=self.character.age,
            character_gender=self.character.gender,
            character_personality=self.character.personality,
            character_background=self.character.background,
            character_appearance=self.character.appearance,
            character_skills=format_list(self.character.skills),
            character_relationships=format_dict(self.character.relationships),
            character_goals=format_list(self.character.goals),
            character_fears=format_list(self.character.fears),
            character_emotions=format_dict(self.character.emotions),
            character_motivations=format_list(self.character.motivations),
            character_values=format_list(self.character.values),
            character_habits=format_list(self.character.habits),
            character_quirks=format_list(self.character.quirks),
            character_history=format_list(self.character.history),
            character_current_state=self.character.current_state or "正常",
            world_context=world_context,
            situation=situation,
        )
        return self.llm.generate(prompt)


class CharacterManager:
    def __init__(self, llm: AIModel):
        self.characters: Dict[str, Character] = {}
        self.agents: Dict[str, CharacterAgent] = {}
        self.llm = llm

    def create_character(self, character: Character) -> str:
        self.characters[character.name] = character
        self.agents[character.name] = CharacterAgent(character, self.llm)
        return f"人物 '{character.name}' 创建成功"

    def get_character(self, character_name: str) -> Optional[Character]:
        return self.characters.get(character_name)

    def update_character(self, character_name: str, **updates) -> str:
        if character_name not in self.characters:
            return f"人物 '{character_name}' 不存在"

        character = self.characters[character_name]
        valid_keys = Character.model_fields.keys()
        safe_updates = {key: value for key, value in updates.items() if key in valid_keys}

        if safe_updates:
            character = character.model_copy(update=safe_updates)
            self.characters[character_name] = character

        self.agents[character_name] = CharacterAgent(character, self.llm)
        return f"人物 '{character_name}' 更新成功"

    def list_characters(self) -> List[str]:
        return list(self.characters.keys())

    def get_character_summary(self, character_name: str) -> str:
        character = self.get_character(character_name)
        if not character:
            return f"人物 '{character_name}' 不存在"

        summary = f"# {character.name}\n\n"
        summary += "## 基本信息\n"
        summary += f"- 年龄: {character.age}\n"
        summary += f"- 性别: {character.gender}\n"
        summary += f"- 所属世界: {character.world}\n\n"
        summary += f"## 外貌\n{character.appearance}\n\n"
        summary += f"## 性格\n{character.personality}\n\n"
        summary += f"## 背景\n{character.background}\n\n"

        if character.skills:
            summary += "## 技能\n"
            for skill in character.skills:
                summary += f"- {skill}\n"
            summary += "\n"

        if character.relationships:
            summary += "## 关系\n"
            for name, relation in character.relationships.items():
                summary += f"- {name}: {relation}\n"
            summary += "\n"

        if character.goals:
            summary += "## 目标\n"
            for goal in character.goals:
                summary += f"- {goal}\n"
            summary += "\n"

        if character.fears:
            summary += "## 恐惧\n"
            for fear in character.fears:
                summary += f"- {fear}\n"

        return summary

    def get_agent(self, character_name: str) -> Optional[CharacterAgent]:
        return self.agents.get(character_name)
