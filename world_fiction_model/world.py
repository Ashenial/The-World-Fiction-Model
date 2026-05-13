from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class WorldSetting(BaseModel):
    name: str = Field(..., description="世界名称")
    description: str = Field(..., description="世界描述")
    rules: List[str] = Field(default_factory=list, description="世界规则")
    history: str = Field(default="", description="世界历史")
    geography: str = Field(default="", description="地理环境")
    cultures: List[str] = Field(default_factory=list, description="文化背景")
    magic_system: Optional[str] = Field(None, description="魔法或科技体系")
    timeline: List[Dict[str, str]] = Field(default_factory=list, description="时间线")


class WorldManager:
    def __init__(self):
        self.worlds: Dict[str, WorldSetting] = {}

    def create_world(self, world: WorldSetting) -> str:
        self.worlds[world.name] = world
        return f"世界 '{world.name}' 创建成功"

    def get_world(self, world_name: str) -> Optional[WorldSetting]:
        return self.worlds.get(world_name)

    def update_world(self, world_name: str, **updates) -> str:
        if world_name not in self.worlds:
            return f"世界 '{world_name}' 不存在"

        world = self.worlds[world_name]
        valid_keys = WorldSetting.model_fields.keys()
        safe_updates = {key: value for key, value in updates.items() if key in valid_keys}

        if safe_updates:
            self.worlds[world_name] = world.model_copy(update=safe_updates)

        return f"世界 '{world_name}' 更新成功"

    def list_worlds(self) -> List[str]:
        return list(self.worlds.keys())

    def get_world_summary(self, world_name: str) -> str:
        world = self.get_world(world_name)
        if not world:
            return f"世界 '{world_name}' 不存在"

        summary = f"# {world.name}\n\n"
        summary += f"## 描述\n{world.description}\n\n"

        if world.rules:
            summary += "## 规则\n"
            for rule in world.rules:
                summary += f"- {rule}\n"
            summary += "\n"

        if world.history:
            summary += f"## 历史\n{world.history}\n\n"

        if world.geography:
            summary += f"## 地理\n{world.geography}\n\n"

        if world.cultures:
            summary += "## 文化\n"
            for culture in world.cultures:
                summary += f"- {culture}\n"
            summary += "\n"

        if world.magic_system:
            summary += f"## 魔法/科技体系\n{world.magic_system}\n\n"

        if world.timeline:
            summary += "## 时间线\n"
            for event in world.timeline:
                summary += f"- {event.get('time', '未知')}: {event.get('event', '无描述')}\n"

        return summary
