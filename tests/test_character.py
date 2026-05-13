import unittest

from tests.test_doubles import FakeModel
from world_fiction_model.character import Character, CharacterManager


class TestCharacterManager(unittest.TestCase):
    def setUp(self):
        self.llm = FakeModel()
        self.character_manager = CharacterManager(self.llm)

    def test_create_character(self):
        character = Character(
            name="测试人物",
            age=20,
            gender="男",
            personality="勇敢、聪明",
            background="测试背景",
            appearance="测试外貌",
            skills=["技能1", "技能2"],
            relationships={"其他人物": "朋友"},
            goals=["目标1", "目标2"],
            fears=["恐惧1", "恐惧2"],
            world="测试世界",
        )
        result = self.character_manager.create_character(character)
        self.assertIn("创建成功", result)

    def test_get_character(self):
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

        retrieved_character = self.character_manager.get_character("测试人物")
        self.assertIsNotNone(retrieved_character)
        self.assertEqual(retrieved_character.name, "测试人物")
        self.assertEqual(retrieved_character.age, 20)

    def test_update_character(self):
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

        result = self.character_manager.update_character(
            "测试人物",
            age=21,
            personality="勇敢、聪明、善良",
        )
        self.assertIn("更新成功", result)

        updated_character = self.character_manager.get_character("测试人物")
        self.assertEqual(updated_character.age, 21)
        self.assertEqual(updated_character.personality, "勇敢、聪明、善良")

    def test_list_characters(self):
        character1 = Character(
            name="人物1",
            age=20,
            gender="男",
            personality="勇敢",
            background="背景1",
            appearance="外貌1",
            world="测试世界",
        )
        character2 = Character(
            name="人物2",
            age=18,
            gender="女",
            personality="聪明",
            background="背景2",
            appearance="外貌2",
            world="测试世界",
        )
        self.character_manager.create_character(character1)
        self.character_manager.create_character(character2)

        characters = self.character_manager.list_characters()
        self.assertEqual(len(characters), 2)
        self.assertIn("人物1", characters)
        self.assertIn("人物2", characters)

    def test_get_character_summary(self):
        character = Character(
            name="测试人物",
            age=20,
            gender="男",
            personality="勇敢、聪明",
            background="测试背景",
            appearance="测试外貌",
            skills=["技能1", "技能2"],
            world="测试世界",
        )
        self.character_manager.create_character(character)

        summary = self.character_manager.get_character_summary("测试人物")
        self.assertIn("测试人物", summary)
        self.assertIn("20", summary)
        self.assertIn("男", summary)
        self.assertIn("勇敢、聪明", summary)
        self.assertIn("技能1", summary)

    def test_get_agent(self):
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

        agent = self.character_manager.get_agent("测试人物")
        self.assertIsNotNone(agent)


if __name__ == "__main__":
    unittest.main()
