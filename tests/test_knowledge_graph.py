import unittest

from pydantic import ValidationError
from tests.test_doubles import FakeModel
from world_fiction_model import Character, CharacterManager, WorldManager, WorldSetting
from world_fiction_model.knowledge_graph import (
    Entity,
    KnowledgeGraph,
    Relation,
    _shorten_relation_type,
)


def build_sample_graph() -> KnowledgeGraph:
    """构造一个覆盖多种关系类型的示例图谱"""
    graph = KnowledgeGraph()

    lin_yue = graph.create_entity("林越", type="character", world="苍穹界")
    xuan_ji = graph.create_entity(
        "玄机子", type="character", aliases=["师尊"], world="苍穹界"
    )
    graph.create_entity("苏璃", type="character", world="苍穹界")
    graph.create_entity("幽冥渊", type="location", world="苍穹界")
    graph.create_entity("天裂之战", type="event", world="苍穹界")

    graph.add_fact("林越", "师徒", "玄机子", chapter="第1章")
    graph.add_fact("林越", "同门", "苏璃", chapter="第1章")
    graph.add_fact("苏璃", "师徒", "玄机子", chapter="第2章")
    graph.add_fact("林越", "被放逐至", "幽冥渊", chapter="第5章")
    graph.add_fact("玄机子", "参与", "天裂之战", chapter="第3章")

    assert lin_yue.id and xuan_ji.id
    return graph


class TestEntityModel(unittest.TestCase):
    def test_entity_defaults(self):
        entity = Entity(name="林越")

        self.assertTrue(entity.id.startswith("ent_"))
        self.assertEqual(entity.type, "concept")
        self.assertEqual(entity.aliases, [])
        self.assertEqual(entity.attributes, {})

    def test_relation_confidence_range(self):
        relation = Relation(source="a", target="b", type="师徒", confidence=0.5)
        self.assertEqual(relation.confidence, 0.5)

        with self.assertRaises(ValidationError):
            Relation(source="a", target="b", type="师徒", confidence=1.5)


class TestEntities(unittest.TestCase):
    def setUp(self):
        self.graph = build_sample_graph()

    def test_add_entity(self):
        entity = self.graph.create_entity("青锋剑", type="item")

        self.assertEqual(len(self.graph.entities), 6)
        self.assertEqual(self.graph.get_entity("青锋剑").id, entity.id)

    def test_get_entity_by_id_name_and_alias(self):
        target = self.graph.get_entity("玄机子")

        self.assertEqual(self.graph.get_entity(target.id).name, "玄机子")
        self.assertEqual(self.graph.get_entity("玄机子").id, target.id)
        self.assertEqual(self.graph.get_entity("师尊").id, target.id)

    def test_get_entity_for_unknown_name(self):
        self.assertIsNone(self.graph.get_entity("不存在的人"))
        self.assertIsNone(self.graph.get_entity(""))

    def test_update_entity_rebuilds_name_index(self):
        target = self.graph.get_entity("林越")
        updated = Entity(
            id=target.id, name="林越之影", type="character", aliases=["林越"], world="苍穹界"
        )

        self.graph.add_entity(updated)

        self.assertEqual(self.graph.get_entity("林越之影").id, target.id)
        # 旧名称的索引被清理，别名仍然可用
        self.assertEqual(self.graph.get_entity("林越").id, target.id)
        self.assertEqual(len(self.graph.entities), 5)

    def test_remove_entity_cascades_relations(self):
        self.assertEqual(len(self.graph.relations), 5)

        self.assertTrue(self.graph.remove_entity("林越"))

        self.assertIsNone(self.graph.get_entity("林越"))
        self.assertEqual(len(self.graph.relations), 2)
        self.assertFalse(self.graph.remove_entity("林越"))

    def test_list_entities_with_filters(self):
        self.assertEqual(len(self.graph.list_entities(type="character")), 3)
        self.assertEqual(len(self.graph.list_entities(type="location")), 1)
        self.assertEqual(len(self.graph.list_entities(world="苍穹界")), 5)
        self.assertEqual(len(self.graph.list_entities(world="其他世界")), 0)
        self.assertEqual(len(self.graph.list_entities()), 5)

    def test_add_alias(self):
        self.assertTrue(self.graph.add_alias("幽冥渊", "绝地"))
        self.assertEqual(self.graph.get_entity("绝地").name, "幽冥渊")

        self.assertFalse(self.graph.add_alias("不存在", "别名"))
        self.assertFalse(self.graph.add_alias("幽冥渊", "   "))


class TestRelations(unittest.TestCase):
    def setUp(self):
        self.graph = build_sample_graph()

    def test_add_relation_requires_existing_entities(self):
        with self.assertRaises(ValueError):
            self.graph.add_relation(Relation(source="不存在", target="也没有", type="师徒"))

    def test_add_fact_creates_missing_entities(self):
        relation_id = self.graph.add_fact("林越", "持有", "青锋剑")

        self.assertIsNotNone(self.graph.get_entity("青锋剑"))
        self.assertEqual(self.graph.get_relations(type="持有")[0].id, relation_id)

    def test_add_fact_without_auto_create(self):
        with self.assertRaises(ValueError):
            self.graph.add_fact("林越", "持有", "无名之物", auto_create=False)

    def test_add_fact_keeps_metadata(self):
        self.graph.add_fact(
            "林越",
            "敌对",
            "玄机子",
            chapter="第9章",
            description="得知真相后决裂",
            confidence=0.6,
            source_ref="plot#12",
        )

        relation = self.graph.get_relations(source="林越", target="玄机子", type="敌对")[0]

        self.assertEqual(relation.chapter, "第9章")
        self.assertEqual(relation.confidence, 0.6)
        self.assertEqual(relation.source_ref, "plot#12")

    def test_add_fact_once_skips_duplicates(self):
        self.assertTrue(self.graph.add_fact_once("林越", "持有", "青锋剑"))
        self.assertFalse(self.graph.add_fact_once("林越", "持有", "青锋剑"))

        self.assertEqual(len(self.graph.get_relations(type="持有")), 1)

    def test_add_fact_once_distinguishes_direction(self):
        self.assertTrue(self.graph.add_fact_once("林越", "关注", "苏璃"))
        self.assertTrue(self.graph.add_fact_once("苏璃", "关注", "林越"))

        self.assertEqual(len(self.graph.get_relations(type="关注")), 2)

    def test_get_relations_with_filters(self):
        lin_yue = self.graph.get_entity("林越")

        self.assertEqual(len(self.graph.get_relations(source=lin_yue.id)), 3)
        self.assertEqual(len(self.graph.get_relations(target="玄机子")), 2)
        self.assertEqual(len(self.graph.get_relations(type="师徒")), 2)
        self.assertEqual(len(self.graph.get_relations()), 5)
        self.assertEqual(len(self.graph.get_relations(source="不存在")), 0)

    def test_remove_relation(self):
        relation = self.graph.get_relations(type="被放逐至")[0]

        self.assertTrue(self.graph.remove_relation(relation.id))
        self.assertEqual(len(self.graph.relations), 4)
        self.assertFalse(self.graph.remove_relation(relation.id))


class TestGraphQueries(unittest.TestCase):
    def setUp(self):
        self.graph = build_sample_graph()

    def test_neighbors_depth_one(self):
        names = {entity.name for entity in self.graph.neighbors("林越", depth=1)}
        self.assertEqual(names, {"玄机子", "苏璃", "幽冥渊"})

    def test_neighbors_depth_two(self):
        names = {entity.name for entity in self.graph.neighbors("林越", depth=2)}
        self.assertEqual(names, {"玄机子", "苏璃", "幽冥渊", "天裂之战"})

    def test_neighbors_invalid_input(self):
        self.assertEqual(self.graph.neighbors("不存在"), [])
        self.assertEqual(self.graph.neighbors("林越", depth=0), [])

    def test_related_facts(self):
        facts = self.graph.related_facts("林越")

        self.assertIn("林越 -[师徒]-> 玄机子 @ 第1章", facts)
        self.assertIn("林越 -[被放逐至]-> 幽冥渊 @ 第5章", facts)
        # 与林越无关的事实不应出现
        self.assertNotIn("苏璃 -[师徒]-> 玄机子 @ 第2章", facts)
        self.assertEqual(self.graph.related_facts("不存在"), [])

    def test_related_facts_depth_two(self):
        facts = self.graph.related_facts("林越", depth=2)

        # depth=2 额外包含邻居之间的关系
        self.assertIn("苏璃 -[师徒]-> 玄机子 @ 第2章", facts)
        self.assertIn("玄机子 -[参与]-> 天裂之战 @ 第3章", facts)
        self.assertEqual(len(facts), 5)

    def test_find_path(self):
        path = self.graph.find_path("林越", "天裂之战")

        self.assertEqual(path[0], self.graph.get_entity("林越").id)
        self.assertEqual(path[-1], self.graph.get_entity("天裂之战").id)
        self.assertEqual(len(path), 3)

    def test_find_path_same_entity(self):
        entity_id = self.graph.get_entity("林越").id
        self.assertEqual(self.graph.find_path("林越", "林越"), [entity_id])

    def test_find_path_disconnected(self):
        self.graph.create_entity("孤岛", type="location")

        self.assertIsNone(self.graph.find_path("林越", "孤岛"))
        self.assertIsNone(self.graph.find_path("林越", "不存在"))

    def test_entities_mentioned_in(self):
        names = {
            entity.name
            for entity in self.graph.entities_mentioned_in("林越与苏璃在幽冥渊相遇")
        }
        self.assertEqual(names, {"林越", "苏璃", "幽冥渊"})

    def test_entities_mentioned_in_uses_alias(self):
        names = {
            entity.name for entity in self.graph.entities_mentioned_in("师尊点了点头")
        }
        self.assertEqual(names, {"玄机子"})

    def test_entities_mentioned_in_empty_text(self):
        self.assertEqual(self.graph.entities_mentioned_in(""), [])

    def test_get_relevant_context_from_mentions(self):
        context = self.graph.get_relevant_context("林越要和师尊重查天裂之战")

        self.assertIn("相关图谱事实：", context)
        self.assertIn("林越 -[师徒]-> 玄机子 @ 第1章", context)
        self.assertIn("玄机子 -[参与]-> 天裂之战 @ 第3章", context)

    def test_get_relevant_context_deduplicates_and_limits(self):
        context = self.graph.get_relevant_context("林越、苏璃与玄机子", limit=2)

        facts = [line for line in context.splitlines() if line[:1].isdigit()]
        self.assertEqual(len(facts), 2)

    def test_get_relevant_context_without_mentions(self):
        self.assertEqual(self.graph.get_relevant_context("陌生人走进城中"), "无相关图谱事实")

    def test_stats(self):
        stats = self.graph.stats()

        self.assertEqual(stats["entities"], 5)
        self.assertEqual(stats["relations"], 5)
        self.assertEqual(stats["entities_by_type"]["character"], 3)
        self.assertEqual(stats["entities_by_type"]["event"], 1)


class TestSerialization(unittest.TestCase):
    def setUp(self):
        self.graph = build_sample_graph()

    def test_to_dict_and_back(self):
        data = self.graph.to_dict()
        restored = KnowledgeGraph.from_dict(data)

        self.assertEqual(restored.stats(), self.graph.stats())
        self.assertEqual(restored.get_entity("玄机子").aliases, ["师尊"])
        self.assertEqual(len(restored.get_relations(type="师徒")), 2)

    def test_from_dict_without_graph_data(self):
        restored = KnowledgeGraph.from_dict(None)

        self.assertEqual(restored.stats()["entities"], 0)
        self.assertEqual(restored.stats()["relations"], 0)

    def test_from_dict_skips_dangling_relations(self):
        data = self.graph.to_dict()
        data["relations"].append(
            Relation(source="不存在", target="也没有", type="虚构").model_dump()
        )

        restored = KnowledgeGraph.from_dict(data)

        self.assertEqual(restored.stats()["relations"], 5)

    def test_from_dict_skips_invalid_entity(self):
        data = self.graph.to_dict()
        data["entities"].append({"id": "broken"})  # 缺少必填的 name

        restored = KnowledgeGraph.from_dict(data)

        self.assertEqual(restored.stats()["entities"], 5)


class TestShortenRelationType(unittest.TestCase):
    def test_keeps_short_label(self):
        self.assertEqual(_shorten_relation_type("同门"), "同门")

    def test_splits_on_separator(self):
        self.assertEqual(_shorten_relation_type("同门师妹，关系很好"), "同门师妹")
        self.assertEqual(_shorten_relation_type("师徒、亦是仇人"), "师徒")

    def test_truncates_long_text(self):
        result = _shorten_relation_type("这是一段非常长的关系描述没有任何标点")
        self.assertEqual(len(result), 12)

    def test_fallback_for_empty_text(self):
        self.assertEqual(_shorten_relation_type("   "), "相关")


class TestSyncFromManagers(unittest.TestCase):
    def setUp(self):
        self.llm = FakeModel()
        self.world_manager = WorldManager()
        self.character_manager = CharacterManager(self.llm)
        self.graph = KnowledgeGraph()

        self.world_manager.create_world(
            WorldSetting(name="苍穹界", description="浮空岛世界")
        )
        self.character_manager.create_character(
            Character(
                name="林越",
                age=18,
                gender="男",
                personality="沉稳",
                background="边城少年",
                appearance="黑衣",
                world="苍穹界",
                relationships={"苏璃": "同门师妹，关系很好", "玄机子": "师徒"},
            )
        )
        self.character_manager.create_character(
            Character(
                name="苏璃",
                age=17,
                gender="女",
                personality="灵动",
                background="世家之女",
                appearance="白衣",
                world="苍穹界",
            )
        )

    def test_sync_creates_entities(self):
        result = self.graph.sync_from_managers(self.world_manager, self.character_manager)

        self.assertEqual(result["entities"], 3)
        self.assertEqual(self.graph.get_entity("苍穹界").type, "location")
        self.assertEqual(self.graph.get_entity("林越").type, "character")
        # 苏璃是人物，即使先被林越的关系引用到，也必须是 character 类型
        self.assertEqual(self.graph.get_entity("苏璃").type, "character")

    def test_sync_creates_location_relations(self):
        self.graph.sync_from_managers(self.world_manager, self.character_manager)

        self.assertEqual(len(self.graph.get_relations(type="位于")), 2)
        self.assertEqual(len(self.graph.get_relations(source="林越", type="位于")), 1)

    def test_sync_converts_character_relationships(self):
        self.graph.sync_from_managers(self.world_manager, self.character_manager)

        # 长描述被压缩成简短的关系类型
        self.assertEqual(len(self.graph.get_relations(type="同门师妹")), 1)
        self.assertEqual(len(self.graph.get_relations(type="师徒")), 1)
        # 关系描述原文被保留，便于人工核对
        relation = self.graph.get_relations(type="同门师妹")[0]
        self.assertEqual(relation.description, "同门师妹，关系很好")
        self.assertEqual(relation.source_ref, "sync")

    def test_sync_auto_creates_unknown_entities(self):
        result = self.graph.sync_from_managers(self.world_manager, self.character_manager)

        # 玄机子不在人物列表中，作为关系客体被自动创建
        self.assertEqual(result["relations"], 4)
        self.assertIsNotNone(self.graph.get_entity("玄机子"))
        self.assertEqual(self.graph.stats()["entities"], 4)

    def test_sync_is_idempotent(self):
        self.graph.sync_from_managers(self.world_manager, self.character_manager)
        result = self.graph.sync_from_managers(self.world_manager, self.character_manager)

        self.assertEqual(result, {"entities": 0, "relations": 0})
        self.assertEqual(self.graph.stats()["relations"], 4)

    def test_sync_with_empty_managers(self):
        result = self.graph.sync_from_managers(WorldManager(), CharacterManager(self.llm))

        self.assertEqual(result, {"entities": 0, "relations": 0})
        self.assertEqual(self.graph.stats()["entities"], 0)


if __name__ == "__main__":
    unittest.main()
