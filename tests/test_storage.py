import json
import os
import shutil
import unittest

from tests.test_doubles import FakeModel, InMemoryVectorStore
from world_fiction_model import (
    Character,
    CharacterManager,
    KnowledgeGraph,
    MemorySystem,
    StorageManager,
    WorldManager,
    WorldSetting,
)


class TestStorageManager(unittest.TestCase):
    def setUp(self):
        self.llm = FakeModel()
        self.world_manager = WorldManager()
        self.character_manager = CharacterManager(self.llm)
        self.memory_system = MemorySystem(
            "local",
            vectorstore=InMemoryVectorStore(),
            vectorstore_factory=InMemoryVectorStore,
        )
        self.knowledge_graph = KnowledgeGraph()
        self.knowledge_graph.add_fact("测试人物", "位于", "测试世界", chapter="第1章")
        self.storage_manager = StorageManager(
            self.world_manager,
            self.character_manager,
            self.memory_system,
            self.knowledge_graph,
        )

        world = WorldSetting(
            name="测试世界",
            description="这是一个测试世界",
        )
        self.world_manager.create_world(world)

        character = Character(
            name="测试人物",
            age=20,
            gender="男",
            personality="勇敢、聪明",
            background="测试背景",
            appearance="测试外貌",
            world="测试世界",
        )
        self.character_manager.create_character(character)

    def tearDown(self):
        if os.path.exists("projects"):
            shutil.rmtree("projects")
        if os.path.exists("test_project.json"):
            os.remove("test_project.json")
        if os.path.exists("temp_import.json"):
            os.remove("temp_import.json")
        if os.path.exists("legacy_project.json"):
            os.remove("legacy_project.json")

    def test_export_project(self):
        file_path = "test_project.json"
        result = self.storage_manager.export_project(file_path)
        self.assertIn("导出成功", result)
        self.assertTrue(os.path.exists(file_path))

    def test_export_project_includes_graph(self):
        file_path = "test_project.json"
        self.storage_manager.export_project(file_path)

        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        self.assertEqual(data["version"], "1.1")
        self.assertEqual(len(data["graph"]["entities"]), 2)
        self.assertEqual(len(data["graph"]["relations"]), 1)

    def test_import_project_restores_graph(self):
        export_path = "test_project.json"
        self.storage_manager.export_project(export_path)

        self.knowledge_graph.replace_with(KnowledgeGraph())
        self.storage_manager.import_project(export_path)

        self.assertEqual(self.knowledge_graph.stats()["entities"], 2)
        self.assertTrue(self.knowledge_graph.find_path("测试人物", "测试世界"))

    def test_import_legacy_project_clears_graph(self):
        file_path = "legacy_project.json"
        with open(file_path, "w", encoding="utf-8") as file:
            json.dump(
                {"worlds": {}, "characters": {}, "memories": {}, "version": "1.0"}, file
            )

        self.storage_manager.import_project(file_path)

        self.assertEqual(self.knowledge_graph.stats()["entities"], 0)

    def test_import_project(self):
        export_path = "test_project.json"
        self.storage_manager.export_project(export_path)

        self.world_manager = WorldManager()
        self.character_manager = CharacterManager(self.llm)
        self.memory_system = MemorySystem(
            "local",
            vectorstore=InMemoryVectorStore(),
            vectorstore_factory=InMemoryVectorStore,
        )
        self.storage_manager = StorageManager(
            self.world_manager,
            self.character_manager,
            self.memory_system,
        )

        result = self.storage_manager.import_project(export_path)
        self.assertIn("导入成功", result)
        self.assertIn("测试世界", self.world_manager.list_worlds())
        self.assertIn("测试人物", self.character_manager.list_characters())

    def test_save_project(self):
        result = self.storage_manager.save_project("test_project")
        self.assertIn("保存成功", result)

        save_dir = os.path.join(os.getcwd(), "projects")
        file_path = os.path.join(save_dir, "test_project.json")
        self.assertTrue(os.path.exists(file_path))

    def test_load_project(self):
        self.storage_manager.save_project("test_project")

        self.world_manager = WorldManager()
        self.character_manager = CharacterManager(self.llm)
        self.memory_system = MemorySystem(
            "local",
            vectorstore=InMemoryVectorStore(),
            vectorstore_factory=InMemoryVectorStore,
        )
        self.storage_manager = StorageManager(
            self.world_manager,
            self.character_manager,
            self.memory_system,
        )

        result = self.storage_manager.load_project("test_project")
        self.assertIn("导入成功", result)
        self.assertIn("测试世界", self.world_manager.list_worlds())
        self.assertIn("测试人物", self.character_manager.list_characters())

    def test_list_saved_projects(self):
        self.storage_manager.save_project("test_project")
        projects = self.storage_manager.list_saved_projects()
        self.assertIn("test_project", projects)


if __name__ == "__main__":
    unittest.main()
