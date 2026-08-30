import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.test_doubles import ScriptedModel
from world_fiction_model.document_parser import (
    DocumentParser,
    _as_float_dict,
    _as_str_dict,
    _as_str_list,
    _as_timeline,
    extract_text,
)

# 三个解析模板各自独有的角色设定关键词，用于在测试替身中区分请求
WORLD_KEYWORD = "世界观架构师"
CHARACTER_KEYWORD = "角色分析师"
STYLE_KEYWORD = "文学评论家"
RELATION_KEYWORD = "结构化信息提取专家"

WORLD_PAYLOAD = {
    "name": "苍穹界",
    "description": "一个悬浮于云海之上的世界",
    "rules": ["灵气有限", "飞行需许可"],
    "history": "三族大战后进入短暂和平",
    "geography": "由数千座浮空岛组成",
    # 故意使用字符串，验证列表字段的规范化
    "cultures": "尚武",
    "magic_system": "灵气修炼体系",
    "timeline": [{"time": "元年", "event": "天裂之战"}, "灵气枯竭"],
}

CHARACTER_PAYLOAD = [
    {
        "name": "林越",
        # 故意使用字符串型数字，验证年龄转换
        "age": "18",
        "gender": "男",
        "personality": "沉稳寡言",
        "background": "边城出身的少年",
        "appearance": "黑衣短发",
        "skills": ["御剑"],
        "relationships": {"苏璃": "同门"},
        "goals": ["寻找失踪的师尊"],
        "fears": ["失去灵根"],
        "world": "苍穹界",
        # "很高" 无法转换为 float，应被丢弃
        "emotions": {"愤怒": "0.8", "悲伤": "很高"},
        # 故意使用字符串，验证列表字段的规范化
        "motivations": "复仇",
        "values": ["义气"],
        # 故意使用 None，验证缺省处理
        "habits": None,
        "quirks": ["紧张时摸剑柄"],
        "history": ["通过入门试炼"],
        "current_state": "重伤",
    }
]

STYLE_RESPONSE = "请以以下风格进行小说创作：冷峻、克制，多用短句。"

RELATION_PAYLOAD = [
    {
        "subject": "林越",
        "predicate": "师徒",
        "object": "玄机子",
        "evidence": "林越拜玄机子为师",
    },
    {
        "subject": "林越",
        "predicate": "同门",
        "object": "苏璃",
        "evidence": "二人同入门墙",
    },
    {
        # evidence 允许缺失
        "subject": "苏璃",
        "predicate": "参与",
        "object": "天裂之战",
    },
]


def _wrap_json(payload) -> str:
    """模拟大模型用 Markdown 代码块包裹 JSON 的常见输出"""
    return "```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```"


class TestFieldNormalization(unittest.TestCase):
    def test_as_str_list(self):
        self.assertEqual(_as_str_list(["甲", "乙"]), ["甲", "乙"])
        self.assertEqual(_as_str_list("单项"), ["单项"])
        self.assertEqual(_as_str_list(None), [])
        self.assertEqual(_as_str_list("  "), [])

    def test_as_str_dict(self):
        self.assertEqual(_as_str_dict({"苏璃": "同门"}), {"苏璃": "同门"})
        self.assertEqual(_as_str_dict(None), {})

    def test_as_float_dict(self):
        self.assertEqual(_as_float_dict({"愤怒": "0.8"}), {"愤怒": 0.8})
        self.assertEqual(_as_float_dict({"愤怒": "很高"}), {})
        self.assertEqual(_as_float_dict(None), {})

    def test_as_timeline(self):
        timeline = _as_timeline([{"time": "元年", "event": "天裂之战"}, "灵气枯竭"])
        self.assertEqual(
            timeline,
            [{"time": "元年", "event": "天裂之战"}, {"time": "未知", "event": "灵气枯竭"}],
        )
        self.assertEqual(_as_timeline(None), [])


class TestDocumentParser(unittest.TestCase):
    def setUp(self):
        self.llm = (
            ScriptedModel()
            .respond_to(WORLD_KEYWORD, _wrap_json(WORLD_PAYLOAD))
            .respond_to(CHARACTER_KEYWORD, _wrap_json(CHARACTER_PAYLOAD))
            .respond_to(STYLE_KEYWORD, STYLE_RESPONSE)
            .respond_to(RELATION_KEYWORD, _wrap_json(RELATION_PAYLOAD))
        )
        self.parser = DocumentParser(self.llm)

    def test_parse_world(self):
        world = self.parser.parse_world("任意小说正文")

        self.assertIsNotNone(world)
        self.assertEqual(world.name, "苍穹界")
        self.assertEqual(world.rules, ["灵气有限", "飞行需许可"])
        self.assertEqual(world.cultures, ["尚武"])
        self.assertEqual(
            world.timeline,
            [{"time": "元年", "event": "天裂之战"}, {"time": "未知", "event": "灵气枯竭"}],
        )

    def test_parse_world_with_invalid_json(self):
        llm = ScriptedModel().respond_to(WORLD_KEYWORD, "这不是 JSON")
        parser = DocumentParser(llm)

        self.assertIsNone(parser.parse_world("任意小说正文"))

    def test_parse_world_with_empty_response(self):
        parser = DocumentParser(ScriptedModel())
        self.assertIsNone(parser.parse_world("任意小说正文"))

    def test_parse_characters(self):
        characters = self.parser.parse_characters("任意小说正文")

        self.assertEqual(len(characters), 1)
        character = characters[0]
        self.assertEqual(character.age, 18)
        self.assertEqual(character.skills, ["御剑"])
        self.assertEqual(character.relationships, {"苏璃": "同门"})
        self.assertEqual(character.emotions, {"愤怒": 0.8})
        self.assertEqual(character.motivations, ["复仇"])
        self.assertEqual(character.habits, [])
        self.assertEqual(character.quirks, ["紧张时摸剑柄"])
        self.assertEqual(character.history, ["通过入门试炼"])
        self.assertEqual(character.current_state, "重伤")

    def test_parse_characters_with_non_list_response(self):
        llm = ScriptedModel().respond_to(CHARACTER_KEYWORD, json.dumps({"name": "林越"}))
        parser = DocumentParser(llm)

        self.assertEqual(parser.parse_characters("任意小说正文"), [])

    def test_parse_style(self):
        style = self.parser.parse_style("任意小说正文", "冷峻风")

        self.assertIsNotNone(style)
        self.assertEqual(style.name, "冷峻风")
        self.assertEqual(style.prompt_template, STYLE_RESPONSE)

    def test_parse_document(self):
        world, characters, style = self.parser.parse_document("任意小说正文", "冷峻风")

        self.assertEqual(world.name, "苍穹界")
        self.assertEqual(len(characters), 1)
        self.assertEqual(style.name, "冷峻风")

    def test_parse_file_reads_text_file(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "novel.md"
            file_path.write_text("第一章 天裂", encoding="utf-8")

            world, characters, style = self.parser.parse_file(str(file_path))

        self.assertEqual(world.name, "苍穹界")
        self.assertEqual(len(characters), 1)
        self.assertIn("第一章 天裂", self.llm.prompts[0])

    def test_parse_file_uses_injected_extractor(self):
        extracted = []

        def fake_extractor(file_path: str) -> str:
            extracted.append(file_path)
            return "被提取的正文"

        parser = DocumentParser(self.llm, text_extractor=fake_extractor)
        world, _, _ = parser.parse_file("novel.docx")

        self.assertEqual(extracted, ["novel.docx"])
        self.assertEqual(world.name, "苍穹界")

    def test_parse_file_with_unreadable_file(self):
        def broken_extractor(file_path: str) -> str:
            raise ValueError("不支持的文件类型: .pdf")

        parser = DocumentParser(self.llm, text_extractor=broken_extractor)

        self.assertEqual(parser.parse_file("novel.pdf"), (None, [], None))


class TestParseRelations(unittest.TestCase):
    def setUp(self):
        self.llm = ScriptedModel().respond_to(
            RELATION_KEYWORD, _wrap_json(RELATION_PAYLOAD)
        )
        self.parser = DocumentParser(self.llm)

    def test_parse_relations(self):
        triples = self.parser.parse_relations("任意小说正文")

        self.assertEqual(len(triples), 3)
        self.assertEqual(triples[0].subject, "林越")
        self.assertEqual(triples[0].predicate, "师徒")
        self.assertEqual(triples[0].object, "玄机子")
        self.assertEqual(triples[0].evidence, "林越拜玄机子为师")

    def test_parse_relations_without_evidence(self):
        triples = self.parser.parse_relations("任意小说正文")

        self.assertEqual(triples[2].object, "天裂之战")
        self.assertEqual(triples[2].evidence, "")

    def test_parse_relations_skips_incomplete_items(self):
        payload = [
            {"subject": "林越", "predicate": "师徒", "object": "玄机子"},
            # 缺少 predicate，应被跳过
            {"subject": "苏璃", "object": "苍穹界"},
            # 不是对象，应被跳过
            "林越-敌对-魔教",
        ]
        llm = ScriptedModel().respond_to(RELATION_KEYWORD, _wrap_json(payload))
        parser = DocumentParser(llm)

        triples = parser.parse_relations("任意小说正文")

        self.assertEqual(len(triples), 1)
        self.assertEqual(triples[0].object, "玄机子")

    def test_parse_relations_respects_limit(self):
        triples = self.parser.parse_relations("任意小说正文", max_relations=1)

        self.assertEqual(len(triples), 1)

    def test_parse_relations_with_invalid_json(self):
        llm = ScriptedModel().respond_to(RELATION_KEYWORD, "这不是 JSON")
        parser = DocumentParser(llm)

        self.assertEqual(parser.parse_relations("任意小说正文"), [])

    def test_parse_relations_with_non_list_response(self):
        llm = ScriptedModel().respond_to(
            RELATION_KEYWORD, json.dumps({"subject": "林越"})
        )
        parser = DocumentParser(llm)

        self.assertEqual(parser.parse_relations("任意小说正文"), [])

    def test_parse_relations_with_empty_response(self):
        self.assertEqual(DocumentParser(ScriptedModel()).parse_relations("正文"), [])


class TestExtractText(unittest.TestCase):
    def test_reads_plain_text_file(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "novel.txt"
            file_path.write_text("第一章 天裂", encoding="utf-8")

            self.assertEqual(extract_text(str(file_path)), "第一章 天裂")

    def test_reads_docx_file(self):
        fake_docx = types.ModuleType("docx")

        class FakeDocument:
            def __init__(self, file_path):
                self.file_path = file_path

            @property
            def paragraphs(self):
                return [
                    SimpleNamespace(text="第一段"),
                    SimpleNamespace(text="   "),
                    SimpleNamespace(text="第二段"),
                ]

        fake_docx.Document = FakeDocument

        with patch.dict(sys.modules, {"docx": fake_docx}):
            text = extract_text("novel.docx")

        self.assertEqual(text, "第一段\n第二段")

    def test_reads_docx_without_python_docx_installed(self):
        with patch.dict(sys.modules, {"docx": None}):
            with self.assertRaises(ValueError):
                extract_text("novel.docx")

    def test_rejects_unsupported_extension(self):
        with self.assertRaises(ValueError):
            extract_text("novel.pdf")


if __name__ == "__main__":
    unittest.main()
