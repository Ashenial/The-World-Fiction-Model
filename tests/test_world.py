"""世界设定管理模块测试"""

import unittest
from world_fiction_model.world import WorldManager, WorldSetting


class TestWorldManager(unittest.TestCase):
    """测试世界管理器"""
    
    def setUp(self):
        """设置测试环境"""
        self.world_manager = WorldManager()
    
    def test_create_world(self):
        """测试创建世界"""
        world = WorldSetting(
            name="测试世界",
            description="这是一个测试世界",
            rules=["规则1", "规则2"],
            history="测试世界的历史",
            geography="测试世界的地理",
            cultures=["文化1", "文化2"],
            magic_system="测试魔法系统"
        )
        result = self.world_manager.create_world(world)
        self.assertIn("创建成功", result)
    
    def test_get_world(self):
        """测试获取世界"""
        # 先创建一个世界
        world = WorldSetting(
            name="测试世界",
            description="这是一个测试世界"
        )
        self.world_manager.create_world(world)
        
        # 获取世界
        retrieved_world = self.world_manager.get_world("测试世界")
        self.assertIsNotNone(retrieved_world)
        self.assertEqual(retrieved_world.name, "测试世界")
    
    def test_update_world(self):
        """测试更新世界"""
        # 先创建一个世界
        world = WorldSetting(
            name="测试世界",
            description="这是一个测试世界"
        )
        self.world_manager.create_world(world)
        
        # 更新世界
        result = self.world_manager.update_world(
            "测试世界",
            description="更新后的描述"
        )
        self.assertIn("更新成功", result)
        
        # 验证更新
        updated_world = self.world_manager.get_world("测试世界")
        self.assertEqual(updated_world.description, "更新后的描述")
    
    def test_list_worlds(self):
        """测试列出所有世界"""
        # 先创建两个世界
        world1 = WorldSetting(
            name="世界1",
            description="描述1"
        )
        world2 = WorldSetting(
            name="世界2",
            description="描述2"
        )
        self.world_manager.create_world(world1)
        self.world_manager.create_world(world2)
        
        # 列出世界
        worlds = self.world_manager.list_worlds()
        self.assertEqual(len(worlds), 2)
        self.assertIn("世界1", worlds)
        self.assertIn("世界2", worlds)
    
    def test_get_world_summary(self):
        """测试获取世界摘要"""
        # 先创建一个世界
        world = WorldSetting(
            name="测试世界",
            description="这是一个测试世界",
            rules=["规则1", "规则2"],
            history="测试世界的历史"
        )
        self.world_manager.create_world(world)
        
        # 获取摘要
        summary = self.world_manager.get_world_summary("测试世界")
        self.assertIn("测试世界", summary)
        self.assertIn("这是一个测试世界", summary)
        self.assertIn("规则1", summary)
        self.assertIn("测试世界的历史", summary)


if __name__ == "__main__":
    unittest.main()
