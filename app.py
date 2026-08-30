import streamlit as st
import os
from dotenv import load_dotenv

# 使用绝对导入，确保在任何目录下都能正确导入
from world_fiction_model.world import WorldManager, WorldSetting
from world_fiction_model.character import CharacterManager, Character
from world_fiction_model.memory import MemorySystem
from world_fiction_model.plot import PlotSystem
from world_fiction_model.config import settings
from world_fiction_model.ai import ModelFactory
from world_fiction_model.style import StyleManager
from world_fiction_model.storage import StorageManager
from world_fiction_model.document_parser import DocumentParser, extract_text
from world_fiction_model.knowledge_graph import ENTITY_TYPES, KnowledgeGraph

# 页面配置 (必须在所有 st. 命令之前)
st.set_page_config(
    page_title="世界小说模型",
    page_icon="📚",
    layout="wide"
)

# 加载环境变量
load_dotenv()

# ==========================================
# 核心资源缓存与状态管理 (极大提升性能与稳定性)
# ==========================================

@st.cache_resource
def init_llm(model_type: str, openai_key: str, google_key: str, local_name: str):
    """缓存 LLM 实例，避免每次点击按钮都重新加载大模型"""
    if model_type == "OpenAI":
        return ModelFactory.create_model("openai", api_key=openai_key)
    elif model_type == "Google Gemini":
        return ModelFactory.create_model("google", api_key=google_key)
    else:
        return ModelFactory.create_model("local", model_name=local_name)

@st.cache_resource
def init_memory(embed_type: str, openai_key: str):
    """缓存 Chroma 向量库实例"""
    if embed_type == "OpenAI Embedding":
        return MemorySystem(openai_key)
    else:
        return MemorySystem("local")

def init_session_state(llm, memory_system):
    """初始化并持久化各个管理器，防止 Streamlit 刷新导致数据丢失"""
    if "world_manager" not in st.session_state:
        st.session_state.world_manager = WorldManager()
    if "character_manager" not in st.session_state:
        st.session_state.character_manager = CharacterManager(llm)
    if "plot_system" not in st.session_state:
        st.session_state.plot_system = PlotSystem(llm)
    if "style_manager" not in st.session_state:
        st.session_state.style_manager = StyleManager(llm)  # 注入 LLM 激活智能风格学习
    if "knowledge_graph" not in st.session_state:
        st.session_state.knowledge_graph = KnowledgeGraph()
    if "storage_manager" not in st.session_state:
        st.session_state.storage_manager = StorageManager(
            st.session_state.world_manager, 
            st.session_state.character_manager, 
            memory_system,
            st.session_state.knowledge_graph
        )
    
    # 确保当前使用的 LLM 和 Memory 始终是最新的（应对用户切换模型的情况）
    st.session_state.character_manager.llm = llm
    st.session_state.plot_system.llm = llm
    st.session_state.style_manager.llm = llm
    st.session_state.storage_manager.memory_system = memory_system


def import_relations(parser, text: str, graph):
    """用大模型抽取文本中的关系三元组，先展示再写入图谱

    返回 (写入条数, 抽取条数)。已有的相同关系会被跳过，避免与图谱同步
    的结果重复。抽取结果带 0.8 置信度，低于手工录入的 1.0，便于后续
    在图谱中筛选需要人工复核的边。
    """
    triples = parser.parse_relations(text)
    if not triples:
        st.info("没有从文本中抽取到关系")
        return 0, 0

    with st.expander(f"AI 抽取到 {len(triples)} 条关系", expanded=True):
        for triple in triples:
            st.write(f"- {triple.subject} -[{triple.predicate}]-> {triple.object}")
            if triple.evidence:
                st.caption(f"依据：{triple.evidence}")

    added = 0
    for triple in triples:
        if graph.add_fact_once(
            triple.subject,
            triple.predicate,
            triple.object,
            description=triple.evidence,
            confidence=0.8,
            source_ref="document_parse",
        ):
            added += 1

    skipped = len(triples) - added
    if skipped:
        st.success(f"写入 {added} 条关系，跳过 {skipped} 条与图谱中已有关系重复")
    else:
        st.success(f"写入 {added} 条关系")

    return added, len(triples)


def sync_graph(world_manager, character_manager, graph) -> None:
    """把已有的世界与人物同步进图谱，并提示本次新增数量"""
    result = graph.sync_from_managers(world_manager, character_manager)
    st.success(
        f"图谱同步完成：新增 {result['entities']} 个实体、{result['relations']} 条关系"
    )


# ==========================================
# 侧边栏与系统初始化
# ==========================================

st.sidebar.title("世界小说模型 ⚙️")

# 主题切换
theme = st.sidebar.selectbox("选择主题", ["默认", "亮色", "暗色"])
if theme == "暗色":
    st.markdown("""
    <style>
    .stApp { background-color: #1e1e1e; color: #ffffff; }
    .stSidebar { background-color: #2d2d2d; }
    </style>
    """, unsafe_allow_html=True)
elif theme == "亮色":
    st.markdown("""
    <style>
    .stApp { background-color: #f0f2f6; color: #000000; }
    .stSidebar { background-color: #ffffff; }
    </style>
    """, unsafe_allow_html=True)

# ----------------
# 1. 文本生成模型选择
# ----------------
st.sidebar.markdown("### 🤖 核心写作模型")
model_type = st.sidebar.radio("选择大语言模型", ["Google Gemini", "OpenAI", "本地模型"], index=0)

openai_api_key = os.getenv("OPENAI_API_KEY", "")
google_api_key = os.getenv("GOOGLE_API_KEY", "")
local_model_name = "gpt2"

if model_type == "OpenAI":
    if not openai_api_key:
        st.sidebar.error("请在.env文件中设置 OPENAI_API_KEY")
        st.stop()
elif model_type == "Google Gemini":
    if not google_api_key:
        st.sidebar.error("请在.env文件中设置 GOOGLE_API_KEY")
        st.stop()
    st.sidebar.success("✅ 已启用 Gemini 免费模型")
else:
    local_model_name = st.sidebar.selectbox("选择本地模型", ["gpt2", "distilgpt2", "gpt2-medium"])

# ----------------
# 2. 向量记忆模型选择
# ----------------
st.sidebar.markdown("### 🧠 记忆向量模型")
embed_type = st.sidebar.radio(
    "选择 Chroma 库嵌入模型", 
    ["本地免费模型 (HuggingFace)", "OpenAI Embedding"], 
    index=0,
    help="用于长时记忆的语义搜索。推荐使用本地模型以完全免费运行。"
)

if embed_type == "OpenAI Embedding" and not openai_api_key:
    st.sidebar.error("使用 OpenAI 向量模型需要配置 OPENAI_API_KEY")
    st.stop()

# ----------------
# 初始化核心服务
# ----------------
with st.spinner("正在加载 AI 模型与记忆库..."):
    llm = init_llm(model_type, openai_api_key, google_api_key, local_model_name)
    memory_system = init_memory(embed_type, openai_api_key)
    init_session_state(llm, memory_system)

# 为了后续代码简洁，创建局部引用指向 session_state 中的实例
world_manager = st.session_state.world_manager
character_manager = st.session_state.character_manager
plot_system = st.session_state.plot_system
style_manager = st.session_state.style_manager
storage_manager = st.session_state.storage_manager
knowledge_graph = st.session_state.knowledge_graph

st.sidebar.divider()
page = st.sidebar.selectbox(
    "导航菜单",
    ["首页", "世界设定", "人物管理", "情节构思", "人物Agent", "风格管理", "内存管理", "关系图谱", "存储管理"]
)

# ==========================================
# 页面路由逻辑
# ==========================================

# --- 首页 ---
if page == "首页":
    st.title("世界小说模型 📖")
    st.write("一个专为小说创作设计的AI辅助工具 (已适配 LangChain 架构)")
    
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("## 核心功能")
        features = [
            ("🌍", "世界设定管理", "创建和管理小说的背景世界观"),
            ("👤", "人物形象管理", "创建和管理小说中的人物角色"),
            ("🤖", "人物Agent系统", "基于设定为人物创建智能对话代理"),
            ("🧠", "长时记忆", "基于 Chroma 向量库，记住小说中的重要事件"),
            ("📝", "智能情节构思", "基于设定、记忆和定制风格生成情节")
        ]
        for icon, title, description in features:
            with st.expander(f"{icon} {title}"):
                st.write(description)
    
    with col2:
        st.markdown("## 使用流程")
        steps = ["首先创建世界设定", "然后添加人物角色", "定制写作风格", "开始构思和写作"]
        for i, step in enumerate(steps, 1):
            st.markdown(f"**{i}. {step}**")
            st.progress(i / len(steps))

# --- 世界设定 ---
elif page == "世界设定":
    st.title("世界设定管理")
    tab1, tab2, tab3 = st.tabs(["创建世界", "管理世界", "查看世界"])
    
    with tab1:
        st.subheader("创建新世界")
        with st.form("create_world_form"):
            col1, col2 = st.columns(2)
            with col1:
                world_name = st.text_input("世界名称", placeholder="输入世界的名称")
                world_description = st.text_area("世界描述", height=100)
                world_history = st.text_area("世界历史", height=100)
            with col2:
                world_rules = st.text_area("世界规则（每行一条）", height=100)
                world_geography = st.text_area("地理环境", height=100)
                world_cultures = st.text_area("文化背景（每行一条）", height=100)
            
            world_magic_system = st.text_area("魔法/科技系统", height=100)
            submitted = st.form_submit_button("创建世界")
            
            if submitted:
                if world_name and world_description:
                    rules_list = [r.strip() for r in world_rules.split('\n') if r.strip()]
                    cultures_list = [c.strip() for c in world_cultures.split('\n') if c.strip()]
                    
                    world = WorldSetting(
                        name=world_name, description=world_description,
                        rules=rules_list, history=world_history,
                        geography=world_geography, cultures=cultures_list,
                        magic_system=world_magic_system
                    )
                    result = world_manager.create_world(world)
                    st.success(result)
                else:
                    st.error("请至少填写世界名称和描述")
    
    with tab2:
        st.subheader("管理世界")
        worlds = world_manager.list_worlds()
        if worlds:
            selected_world = st.selectbox("选择世界", worlds)
            if selected_world:
                world = world_manager.get_world(selected_world)
                new_name = st.text_input("世界名称", world.name)
                new_description = st.text_area("世界描述", world.description, height=100)
                new_rules = st.text_area("世界规则", '\n'.join(world.rules), height=100)
                new_history = st.text_area("世界历史", world.history, height=100)
                new_geography = st.text_area("地理环境", world.geography, height=100)
                new_cultures = st.text_area("文化背景", '\n'.join(world.cultures), height=100)
                new_magic_system = st.text_area("魔法/科技系统", world.magic_system or "", height=100)
                
                if st.button("更新世界"):
                    r_list = [r.strip() for r in new_rules.split('\n') if r.strip()]
                    c_list = [c.strip() for c in new_cultures.split('\n') if c.strip()]
                    result = world_manager.update_world(
                        selected_world, name=new_name, description=new_description,
                        rules=r_list, history=new_history, geography=new_geography,
                        cultures=c_list, magic_system=new_magic_system
                    )
                    st.success(result)
        else:
            st.info("暂无世界设定，请先创建世界")
            
    with tab3:
        st.subheader("查看世界")
        worlds = world_manager.list_worlds()
        if worlds:
            selected_world = st.selectbox("选择世界", worlds, key="view_world")
            if selected_world:
                st.markdown(world_manager.get_world_summary(selected_world))
        else:
            st.info("暂无世界")

# --- 人物管理 ---
elif page == "人物管理":
    st.title("人物管理")
    tab1, tab2, tab3 = st.tabs(["创建人物", "管理人物", "查看人物"])
    
    with tab1:
        st.subheader("创建新人物")
        col1, col2 = st.columns(2)
        with col1:
            character_name = st.text_input("人物名称")
            character_age = st.number_input("年龄", min_value=0, max_value=10000, step=1)
            character_gender = st.selectbox("性别", ["男", "女", "其他"])
            character_personality = st.text_area("性格描述", height=100)
            character_background = st.text_area("背景故事", height=100)
            character_appearance = st.text_area("外貌描述", height=100)
            character_skills = st.text_area("技能（每行一条）", height=100)
            character_relationships = st.text_area("关系（格式：姓名: 关系）", height=100)
        with col2:
            character_goals = st.text_area("目标（每行一条）", height=100)
            character_fears = st.text_area("恐惧（每行一条）", height=100)
            character_emotions = st.text_area("情绪状态（如：开心: 0.8）", height=100)
            character_motivations = st.text_area("行为动机（每行一条）", height=100)
            character_values = st.text_area("价值观（每行一条）", height=100)
            character_habits = st.text_area("习惯（每行一条）", height=100)
            character_quirks = st.text_area("怪癖（每行一条）", height=100)
            character_history = st.text_area("重要历史事件", height=100)
            
        character_current_state = st.text_area("当前状态", height=68)
        
        worlds = world_manager.list_worlds()
        if worlds:
            character_world = st.selectbox("所属世界", worlds)
        else:
            st.warning("请先创建世界设定再关联人物")
            character_world = ""
            
        if st.button("创建人物"):
            if character_name and character_world:
                def parse_list(text): return [x.strip() for x in text.split('\n') if x.strip()]
                def parse_dict(text):
                    d = {}
                    for line in text.split('\n'):
                        if ':' in line:
                            k, v = line.split(':', 1)
                            d[k.strip()] = v.strip()
                    return d
                def parse_emotions(text):
                    d = {}
                    for line in text.split('\n'):
                        if ':' in line:
                            k, v = line.split(':', 1)
                            try: d[k.strip()] = float(v.strip())
                            except ValueError: pass
                    return d

                character = Character(
                    name=character_name, age=character_age, gender=character_gender,
                    personality=character_personality, background=character_background,
                    appearance=character_appearance, skills=parse_list(character_skills),
                    relationships=parse_dict(character_relationships), goals=parse_list(character_goals),
                    fears=parse_list(character_fears), world=character_world,
                    emotions=parse_emotions(character_emotions), motivations=parse_list(character_motivations),
                    values=parse_list(character_values), habits=parse_list(character_habits),
                    quirks=parse_list(character_quirks), history=parse_list(character_history),
                    current_state=character_current_state.strip()
                )
                result = character_manager.create_character(character)
                st.success(result)
            else:
                st.error("请填写人物名称并选择所属世界")
                
    with tab2:
        st.subheader("管理人物")
        characters = character_manager.list_characters()
        if characters:
            selected_char = st.selectbox("选择要编辑的人物", characters)
            if selected_char:
                char = character_manager.get_character(selected_char)
                new_state = st.text_area("更新当前状态", char.current_state)
                # 为保持 UI 简洁，此处仅展示部分更新，你可以自行扩展其他字段
                if st.button("快速更新状态"):
                    result = character_manager.update_character(selected_char, current_state=new_state)
                    st.success(result)
        else:
            st.info("暂无人物")
            
    with tab3:
        st.subheader("查看人物")
        characters = character_manager.list_characters()
        if characters:
            selected_char = st.selectbox("选择人物", characters, key="view_char")
            if selected_char:
                st.markdown(character_manager.get_character_summary(selected_char))
        else:
            st.info("暂无人物")

# --- 情节构思 ---
elif page == "情节构思":
    st.title("情节构思")
    worlds = world_manager.list_worlds()
    characters = character_manager.list_characters()
    
    if not worlds or not characters:
        st.warning("请确保已创建至少一个世界和一个人物")
    else:
        selected_world = st.selectbox("选择故事所在世界", worlds)
        selected_characters = st.multiselect("选择参与人物", characters)
        
        if selected_world and selected_characters:
            world_context = world_manager.get_world_summary(selected_world)
            character_context = "\n".join([character_manager.get_character_summary(c) for c in selected_characters])
            
            styles = style_manager.list_styles()
            selected_style = st.selectbox("写作风格", styles)
            st.caption(f"当前风格提示：{style_manager.get_style_description(selected_style)}")
            
            existing_plot = st.text_area("已有情节 / 前情提要", height=100)
            plot_prompt = st.text_area("当前情节发展要求", height=100, placeholder="主角推开门，发现了什么...")
            
            if st.button("🪄 生成情节"):
                with st.spinner("AI 正在构思中，请稍候..."):
                    retrieval_query = "\n".join(
                        [selected_world, *selected_characters, existing_plot, plot_prompt]
                    )
                    relevant_memories = memory_system.get_relevant_memories(retrieval_query)
                    graph_context = knowledge_graph.get_relevant_context(retrieval_query)
                    plot = plot_system.generate_plot(
                        world_context=world_context, character_context=character_context,
                        existing_plot=existing_plot, relevant_memories=relevant_memories,
                        graph_context=graph_context, style=selected_style
                    )
                    st.subheader("📜 生成的情节")
                    st.write(plot)
                    
                    consistency_result = memory_system.check_consistency(plot, selected_world)
                    with st.expander("查看设定一致性检查结果"):
                        st.write(consistency_result)
                    
                    memory_system.add_plot_memory(plot, selected_world, selected_characters)
                    st.success("✨ 情节已自动存入 Chroma 向量记忆库！")

# --- 人物Agent ---
elif page == "人物Agent":
    st.title("🎭 人物Agent系统 (角色扮演)")
    characters = character_manager.list_characters()
    
    if not characters:
        st.warning("请先创建人物")
    else:
        selected_character = st.selectbox("选择你要对话/驱动的人物", characters)
        previous_context = st.text_area("之前的情境（可选）", height=80)
        situation = st.text_area("当前遭遇的情境或对话", height=150)
        
        if selected_character and situation:
            char = character_manager.get_character(selected_character)
            world_context = world_manager.get_world_summary(char.world) if char.world in world_manager.list_worlds() else "未知世界"
            
            if st.button("🎭 生成人物反应"):
                with st.spinner(f"正在代入 {selected_character} 的人格..."):
                    agent = character_manager.get_agent(selected_character)
                    response = agent.act(situation, world_context, previous_context)
                    
                    st.subheader(f"🗣️ {selected_character} 的反应：")
                    st.info(response)
                    
                    memory_system.add_memory(f"{selected_character}在特定情境下的反应: {response}", 
                                             {"type": "character_action", "character": selected_character})

# --- 风格管理 ---
elif page == "风格管理":
    st.title("风格定制与学习")
    tab1, tab2 = st.tabs(["现有风格", "由 AI 深度学习新风格"])
    
    with tab1:
        for style_name in style_manager.list_styles():
            style = style_manager.get_style(style_name)
            with st.expander(f"✍️ {style.name}"):
                st.write(f"**描述:** {style.description}")
                st.code(style.prompt_template, language="text")
                
    with tab2:
        st.info("得益于升级版架构，AI 现在可以真正阅读你的文本，并自动总结提炼成优质的 Prompt。")
        style_name = st.text_input("新风格名称 (如：克苏鲁风)")
        style_text = st.text_area("输入典型样例文本 (越详细越好)", height=250)
        
        if st.button("🧠 让 AI 分析并学习风格"):
            if style_name and style_text:
                with st.spinner("AI 正在深度解析文本风格与遣词造句的规律..."):
                    result = style_manager.learn_style_from_text(style_name, style_text)
                    st.success(result)
            else:
                st.error("请输入名称和样例文本")

# --- 内存管理 ---
elif page == "内存管理":
    st.title("🧠 向量库内存管理 (Chroma DB)")
    
    stats = memory_system.get_memory_stats()
    col1, col2 = st.columns(2)
    col1.metric("总记忆片段数", stats.get("total_memories", "错误"))
    col2.metric("当前 Collection", stats.get("collection_name", "错误"))
    
    st.divider()
    max_count = st.number_input("清理瘦身：仅保留最近的记忆数", min_value=10, value=100)
    
    col3, col4 = st.columns(2)
    if col3.button("🧹 清理冗余内存"):
        st.success(memory_system.prune_memories(max_count))
    if col4.button("🗑️ 危险：一键清空所有记忆", type="primary"):
        st.warning(memory_system.clear_memories())

# --- 关系图谱 ---
elif page == "关系图谱":
    st.title("🕸️ 关系图谱")
    st.caption(
        "用结构化方式记录人物、地点、事件之间的关系。它和向量记忆是互补的："
        "记忆负责模糊召回，图谱负责精确关系与多跳查询。"
    )

    stats = knowledge_graph.stats()
    col1, col2 = st.columns(2)
    col1.metric("实体数", stats["entities"])
    col2.metric("关系数", stats["relations"])
    
    if st.button("🔄 从已有世界与人物同步"):
        sync_graph(world_manager, character_manager, knowledge_graph)

    tab1, tab2, tab3 = st.tabs(["添加实体", "添加关系", "查询关系"])

    with tab1:
        with st.form("add_entity_form"):
            entity_name = st.text_input("实体名称", placeholder="如：玄机子")
            entity_type = st.selectbox("实体类型", list(ENTITY_TYPES))
            entity_aliases = st.text_input("别名（逗号分隔）", placeholder="如：师尊, 掌门")
            entity_world = st.selectbox("所属世界", [""] + world_manager.list_worlds())
            submitted = st.form_submit_button("添加实体")

            if submitted:
                if entity_name:
                    entity = knowledge_graph.create_entity(
                        entity_name,
                        type=entity_type,
                        aliases=[a.strip() for a in entity_aliases.split(",") if a.strip()],
                        world=entity_world,
                    )
                    st.success(f"实体 '{entity.name}' 添加成功（id: {entity.id}）")
                else:
                    st.error("请填写实体名称")

    with tab2:
        with st.form("add_relation_form"):
            col1, col2 = st.columns(2)
            with col1:
                source_name = st.text_input("源实体", placeholder="如：林越")
                relation_type = st.text_input("关系类型", placeholder="如：师徒 / 敌对 / 位于")
            with col2:
                target_name = st.text_input("目标实体", placeholder="如：玄机子")
                relation_chapter = st.text_input("章节 / 时间点", placeholder="如：第1章")
            relation_description = st.text_area("关系描述", height=68)

            submitted = st.form_submit_button("添加关系")

            if submitted:
                if source_name and target_name and relation_type:
                    relation_id = knowledge_graph.add_fact(
                        source_name,
                        relation_type,
                        target_name,
                        description=relation_description,
                        chapter=relation_chapter or None,
                        source_ref="manual",
                    )
                    st.success(f"关系添加成功（id: {relation_id}）")
                else:
                    st.error("请填写源实体、关系类型与目标实体")

    with tab3:
        entities = knowledge_graph.list_entities()
        if not entities:
            st.info("暂无实体，请先在「添加实体」中创建")
        else:
            selected_entity = st.selectbox("选择实体", [entity.name for entity in entities])

            facts = knowledge_graph.related_facts(selected_entity)
            if facts:
                st.markdown("**相关事实**")
                for fact in facts:
                    st.write(f"- {fact}")
            else:
                st.info(f"'{selected_entity}' 暂无关系记录")

            neighbors = knowledge_graph.neighbors(selected_entity)
            if neighbors:
                st.markdown("**直接关联的实体**")
                st.write("、".join(entity.name for entity in neighbors))

# --- 存储管理 ---
elif page == "存储管理":
    st.title("💾 项目存档与读档")
    st.info("升级版的存储系统现在已经支持将 **世界、人物、以及 Chroma 向量记忆** 进行完整的 100% 序列化导出！")
    
    tab1, tab2, tab3, tab4 = st.tabs(["本地保存", "本地加载", "导出/导入 JSON", "文档解析导入"])
    
    with tab1:
        project_name = st.text_input("项目名称")
        if st.button("保存至本地 Projects 目录"):
            if project_name:
                st.success(storage_manager.save_project(project_name))
                
    with tab2:
        saved_projects = storage_manager.list_saved_projects()
        if saved_projects:
            selected_project = st.selectbox("选择历史项目", saved_projects)
            if st.button("读取项目存档"):
                with st.spinner("正在重建世界设定、人物模型及向量记忆库..."):
                    st.success(storage_manager.load_project(selected_project))
                    # 重载后强制刷新界面状态
                    st.rerun()
        else:
            st.info("未在本地发现存档")
            
    with tab3:
        export_name = st.text_input("导出文件名 (无需加.json)", "my_novel_project")
        if st.button("📦 打包生成下载文件"):
            file_path = f"{export_name}.json"
            result = storage_manager.export_project(file_path)
            if os.path.exists(file_path):
                with open(file_path, "rb") as f:
                    st.download_button("⬇️ 点击下载项目文件", data=f, file_name=file_path, mime="application/json")
        
        st.divider()
        uploaded_file = st.file_uploader("📂 上传之前导出的 JSON 存档", type=["json"])
        if uploaded_file and st.button("导入该存档"):
            file_path = "temp_import.json"
            with open(file_path, 'wb') as f:
                f.write(uploaded_file.getvalue())
            with st.spinner("正在解析并挂载向量数据库..."):
                st.success(storage_manager.import_project(file_path))
                os.remove(file_path)
    
    with tab4:
        st.subheader("文档解析导入")
        st.info("上传长文本文档，自动解析世界观、人物和写作风格")
        
        # 创建文档解析器
        parser = DocumentParser(llm)
        
        # 上传文件
        uploaded_files = st.file_uploader(
            "选择要解析的文档文件", 
            type=["txt", "md", "docx"],
            accept_multiple_files=True
        )
        
        if uploaded_files:
            style_name = st.text_input("风格名称", "document_style")
            # 关系抽取需要额外一次大模型调用，默认关闭
            extract_relations = st.checkbox(
                "同时让 AI 抽取关系三元组（额外调用一次大模型）", value=False
            )
            
            if st.button("开始解析"):
                for file in uploaded_files:
                    with st.spinner(f"正在解析文件: {file.name}"):
                        # 保存临时文件
                        temp_path = f"temp_{file.name}"
                        with open(temp_path, 'wb') as f:
                            f.write(file.getvalue())
                        
                        try:
                            # 先提取纯文本，后续解析与关系抽取共用
                            text = extract_text(temp_path)
                        except Exception as error:
                            st.error(f"读取文件失败: {error}")
                            continue
                        finally:
                            # 清理临时文件
                            os.remove(temp_path)
                        
                        # 解析文档
                        world, characters, style = parser.parse_document(text, style_name)
                        
                        # 导入解析结果
                        if world:
                            world_manager.create_world(world)
                            st.success(f"成功导入世界观: {world.name}")
                        
                        if characters:
                            for character in characters:
                                character_manager.create_character(character)
                            st.success(f"成功导入 {len(characters)} 个人物")
                        
                        if style:
                            style_manager.add_style(style)
                            st.success(f"成功导入风格: {style.name}")
                        
                        # 把解析出的世界与人物同步进知识图谱
                        sync_graph(world_manager, character_manager, knowledge_graph)
                        
                        if extract_relations:
                            import_relations(parser, text, knowledge_graph)
            
        # 文本输入选项
        st.divider()
        st.subheader("直接输入文本")
        text_input = st.text_area("输入要解析的文本", height=300)
        text_style_name = st.text_input("风格名称", "text_style")
        extract_relations_text = st.checkbox(
            "同时让 AI 抽取关系三元组（额外调用一次大模型）",
            value=False,
            key="extract_relations_text",
        )
        
        if st.button("解析文本"):
            if text_input:
                with st.spinner("正在解析文本..."):
                    world, characters, style = parser.parse_document(text_input, text_style_name)
                    
                    if world:
                        world_manager.create_world(world)
                        st.success(f"成功导入世界观: {world.name}")
                    
                    if characters:
                        for character in characters:
                            character_manager.create_character(character)
                        st.success(f"成功导入 {len(characters)} 个人物")
                    
                    if style:
                        style_manager.add_style(style)
                        st.success(f"成功导入风格: {style.name}")
                    
                    # 把解析出的世界与人物同步进知识图谱
                    sync_graph(world_manager, character_manager, knowledge_graph)
                    
                    if extract_relations_text:
                        import_relations(parser, text_input, knowledge_graph)
