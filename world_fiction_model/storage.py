import json
import os

from langchain_core.documents import Document

from .character import Character, CharacterManager
from .knowledge_graph import KnowledgeGraph
from .memory import MemorySystem
from .world import WorldManager, WorldSetting

# 1.0 只有世界、人物与记忆；1.1 起额外包含知识图谱
PROJECT_VERSION = "1.1"


class StorageManager:
    def __init__(
        self,
        world_manager: WorldManager,
        character_manager: CharacterManager,
        memory_system: MemorySystem,
        knowledge_graph: KnowledgeGraph = None,
    ):
        self.world_manager = world_manager
        self.character_manager = character_manager
        self.memory_system = memory_system
        # 可选依赖，未注入时存档行为与 1.0 完全一致
        self.knowledge_graph = knowledge_graph

    def export_project(self, file_path: str) -> str:
        try:
            project_data = {
                "worlds": {},
                "characters": {},
                "memories": {},
                "graph": self._dump_graph(),
                "version": PROJECT_VERSION,
            }

            for world_name in self.world_manager.list_worlds():
                world = self.world_manager.get_world(world_name)
                if world:
                    project_data["worlds"][world_name] = world.model_dump()

            for character_name in self.character_manager.list_characters():
                character = self.character_manager.get_character(character_name)
                if character:
                    project_data["characters"][character_name] = character.model_dump()

            try:
                memory_data = self.memory_system.vectorstore.get()
                project_data["memories"] = {
                    "documents": memory_data.get("documents", []),
                    "metadatas": memory_data.get("metadatas", []),
                }
            except Exception as error:
                print(f"警告: 记忆导出失败, 错误: {error}")

            with open(file_path, "w", encoding="utf-8") as file:
                json.dump(project_data, file, ensure_ascii=False, indent=2)

            return f"项目导出成功，保存到 {file_path}"
        except Exception as error:
            return f"导出失败: {error}"

    def _dump_graph(self) -> dict:
        """导出图谱数据，未注入图谱时返回空结构"""
        if self.knowledge_graph is None:
            return {"entities": [], "relations": []}

        return self.knowledge_graph.to_dict()

    def import_project(self, file_path: str) -> str:
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                project_data = json.load(file)

            if "worlds" in project_data:
                for world_data in project_data["worlds"].values():
                    world = WorldSetting(**world_data)
                    self.world_manager.create_world(world)

            if "characters" in project_data:
                for character_data in project_data["characters"].values():
                    character = Character(**character_data)
                    self.character_manager.create_character(character)

            if "memories" in project_data:
                documents = project_data["memories"].get("documents", [])
                metadatas = project_data["memories"].get("metadatas", [])

                if documents:
                    self.memory_system.clear_memories()
                    docs_to_add = [
                        Document(page_content=document, metadata=metadata)
                        for document, metadata in zip(documents, metadatas)
                    ]
                    self.memory_system.vectorstore.add_documents(docs_to_add)

            # 图谱按"读档即整体替换"处理，避免重复导入产生同名重复实体
            if self.knowledge_graph is not None:
                self.knowledge_graph.replace_with(
                    KnowledgeGraph.from_dict(project_data.get("graph"))
                )

            return f"项目导入成功，从 {file_path} 加载"
        except Exception as error:
            return f"导入失败: {error}"

    def save_project(self, project_name: str) -> str:
        save_dir = os.path.join(os.getcwd(), "projects")
        os.makedirs(save_dir, exist_ok=True)
        file_path = os.path.join(save_dir, f"{project_name}.json")

        result = self.export_project(file_path)
        if "导出成功" in result:
            return f"项目保存成功，保存到 {file_path}"
        return result

    def load_project(self, project_name: str) -> str:
        save_dir = os.path.join(os.getcwd(), "projects")
        file_path = os.path.join(save_dir, f"{project_name}.json")

        if not os.path.exists(file_path):
            return f"项目文件不存在: {file_path}"

        return self.import_project(file_path)

    def list_saved_projects(self) -> list[str]:
        save_dir = os.path.join(os.getcwd(), "projects")
        if not os.path.exists(save_dir):
            return []

        return [
            os.path.splitext(file)[0]
            for file in os.listdir(save_dir)
            if file.endswith(".json")
        ]
