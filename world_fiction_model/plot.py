from langchain_core.prompts import PromptTemplate
from typing import List, Dict, Optional
from .ai import AIModel
from .style import StyleManager


class PlotSystem:
    """情节构思系统"""
    
    def __init__(self, llm: AIModel):
        self.llm = llm
        self.style_manager = StyleManager()
        
        # 更新：使用原生的 PromptTemplate 替代 ChatPromptTemplate
        # 保证 format() 输出为纯净的字符串，完美适配 AIModel 的 prompt 规范
        self.plot_template = PromptTemplate.from_template(
            """{style_prompt}
            
            基于以下信息，为小说构思一个合理的情节发展：
            
            世界设定：
            {world_context}
            
            人物信息：
            {character_context}
            
            已有情节：
            {existing_plot}
            
            相关记忆：
            {relevant_memories}

            相关图谱事实：
            {graph_context}
            
            请生成一个符合世界设定和人物性格的情节发展，包括：
            1. 情节概述
            2. 关键场景描述
            3. 人物互动
            4. 情节发展的合理性说明
            
            情节应该符合世界规则，并且考虑到人物的性格、目标和关系。"""
        )
    
    def generate_plot(
        self,
        world_context: str,
        character_context: str,
        existing_plot: str = "",
        relevant_memories: str = "",
        graph_context: str = "",
        style: str = "default",
    ) -> str:
        """生成情节"""
        style_prompt = self.style_manager.get_style_prompt(style)
        prompt = self.plot_template.format(
            style_prompt=style_prompt,
            world_context=world_context,
            character_context=character_context,
            existing_plot=existing_plot,
            relevant_memories=relevant_memories,
            graph_context=graph_context or "无相关图谱事实",
        )
        
        response = self.llm.generate(prompt)
        return response
    
    def generate_scene(self, world_context: str, character_context: str, scene_description: str, style: str = "default") -> str:
        """生成具体场景"""
        style_prompt = self.style_manager.get_style_prompt(style)
        
        # 更新：使用原生的 PromptTemplate
        scene_template = PromptTemplate.from_template(
            """{style_prompt}
            
            基于以下信息，生成一个详细的场景描述：
            
            世界设定：
            {world_context}
            
            人物信息：
            {character_context}
            
            场景要求：
            {scene_description}
            
            请生成一个详细的场景描述，包括：
            1. 环境描写
            2. 人物动作和对话
            3. 情感表达
            4. 场景的意义和作用
            
            描述应该符合世界设定和人物性格，语言生动具体。"""
        )
        
        prompt = scene_template.format(
            style_prompt=style_prompt,
            world_context=world_context,
            character_context=character_context,
            scene_description=scene_description
        )
        
        response = self.llm.generate(prompt)
        return response
    
    def optimize_plot(self, plot: str, world_context: str, character_context: str, style: str = "default") -> str:
        """优化情节"""
        style_prompt = self.style_manager.get_style_prompt(style)
        
        # 更新：使用原生的 PromptTemplate
        optimize_template = PromptTemplate.from_template(
            """{style_prompt}
            
            请根据以下信息，优化给定的情节：
            
            世界设定：
            {world_context}
            
            人物信息：
            {character_context}
            
            原始情节：
            {plot}
            
            请从以下方面优化情节：
            1. 情节的合理性和连贯性
            2. 人物行为的一致性
            3. 情节的吸引力和张力
            4. 与世界设定的契合度
            
            提供优化后的情节，并说明优化的理由。"""
        )
        
        prompt = optimize_template.format(
            style_prompt=style_prompt,
            world_context=world_context,
            character_context=character_context,
            plot=plot
        )
        
        response = self.llm.generate(prompt)
        return response