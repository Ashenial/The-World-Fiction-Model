import unittest

from tests.test_doubles import InMemoryVectorStore
from world_fiction_model.memory import MemorySystem


class TestMemorySystem(unittest.TestCase):
    def setUp(self):
        self.memory_system = MemorySystem(
            "local",
            vectorstore=InMemoryVectorStore(),
            vectorstore_factory=InMemoryVectorStore,
        )

    def test_add_memory(self):
        result = self.memory_system.add_memory("测试记忆内容", {"type": "test", "category": "test"})
        self.assertIn("添加成功", result)

    def test_search_memories(self):
        self.memory_system.add_memory("测试记忆1", {"type": "test", "category": "test1"})
        self.memory_system.add_memory("测试记忆2", {"type": "test", "category": "test2"})

        results = self.memory_system.search_memories("测试记忆")
        self.assertGreater(len(results), 0)

    def test_get_relevant_memories(self):
        self.memory_system.add_memory("测试记忆内容", {"type": "test"})

        result = self.memory_system.get_relevant_memories("测试")
        self.assertIn("测试记忆内容", result)

    def test_clear_memories(self):
        self.memory_system.add_memory("测试记忆内容", {"type": "test"})

        result = self.memory_system.clear_memories()
        self.assertIn("已清空", result)

        result = self.memory_system.get_relevant_memories("测试")
        self.assertIn("无相关记忆", result)

    def test_prune_memories(self):
        for index in range(10):
            self.memory_system.add_memory(f"测试记忆{index}", {"type": "test", "index": index})

        result = self.memory_system.prune_memories(max_count=5)
        self.assertIn("保留最近 5 条记忆", result)

    def test_get_memory_stats(self):
        self.memory_system.add_memory("测试记忆", {"type": "test"})

        stats = self.memory_system.get_memory_stats()
        self.assertIn("total_memories", stats)
        self.assertGreater(stats["total_memories"], 0)

    def test_add_plot_memory(self):
        result = self.memory_system.add_plot_memory("测试情节", "测试世界", ["人物1", "人物2"])
        self.assertIn("添加成功", result)

    def test_get_plot_memories(self):
        self.memory_system.add_plot_memory("测试情节1", "测试世界", ["人物1"])
        self.memory_system.add_plot_memory("测试情节2", "测试世界", ["人物2"])

        memories = self.memory_system.get_plot_memories("测试世界")
        self.assertEqual(len(memories), 2)

    def test_get_character_memories(self):
        self.memory_system.add_plot_memory("测试情节", "测试世界", ["人物1", "人物2"])

        memories = self.memory_system.get_character_memories("人物1")
        self.assertGreater(len(memories), 0)

    def test_check_consistency(self):
        self.memory_system.add_plot_memory("测试情节", "测试世界", ["人物1"])

        result = self.memory_system.check_consistency("新的情节", "测试世界")
        self.assertIn("一致性检查完成", result)


if __name__ == "__main__":
    unittest.main()
