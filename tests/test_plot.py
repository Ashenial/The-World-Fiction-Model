import unittest

from tests.test_doubles import ScriptedModel
from world_fiction_model.plot import PlotSystem


class TestPlotSystem(unittest.TestCase):
    def test_generate_plot_includes_graph_context(self):
        llm = ScriptedModel(default="ok")
        plot_system = PlotSystem(llm)

        result = plot_system.generate_plot(
            world_context="苍穹界：浮空岛世界",
            character_context="林越：边城少年",
            existing_plot="林越被放逐。",
            relevant_memories="相关记忆：林越曾救过苏璃",
            graph_context="相关图谱事实：林越 -[同门]-> 苏璃",
        )

        self.assertEqual(result, "ok")
        self.assertEqual(len(llm.prompts), 1)
        prompt = llm.prompts[0]
        self.assertIn("相关记忆：林越曾救过苏璃", prompt)
        self.assertIn("相关图谱事实：林越 -[同门]-> 苏璃", prompt)

    def test_generate_plot_defaults_empty_graph_context(self):
        llm = ScriptedModel(default="ok")
        plot_system = PlotSystem(llm)

        plot_system.generate_plot(
            world_context="苍穹界",
            character_context="林越",
            relevant_memories="无相关记忆",
        )

        self.assertIn("无相关图谱事实", llm.prompts[0])


if __name__ == "__main__":
    unittest.main()
