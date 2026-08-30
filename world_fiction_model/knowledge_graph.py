"""知识图谱模块

为小说世界提供结构化事实存储：实体（人物 / 地点 / 事件 / 物品 / 势力 / 概念）
以及实体之间带时序的关系。

它与 `MemorySystem` 的向量记忆是互补关系：

- 向量记忆：擅长模糊语义召回，回答"哪些记忆和这件事相关"
- 知识图谱：擅长精确关系与多跳查询，回答"林越和苏璃是什么关系""天裂之战时谁在场"

当前阶段只提供纯离线的存储、查询与序列化能力。关系抽取（由 LLM 从文本生成
三元组）与混合检索属于后续阶段，届时复用本模块的 `add_fact()` 即可。
"""

from __future__ import annotations

import uuid
from collections import deque
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

# 预定义的实体类型，仅用于约定与 UI 展示，不做强制校验
ENTITY_TYPES = ("character", "location", "event", "item", "faction", "concept")


def _new_id(prefix: str) -> str:
    """生成稳定且可读的短 id"""
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def _normalize_name(name: str) -> str:
    """名称归一化，用于名称与别名的索引查找"""
    return name.strip().lower()


# 关系类型应保持简短，便于查询与展示；这些标点用于截断长描述
_RELATION_SEPARATORS = ("，", ",", "、", "；", ";", "。", " ")
_RELATION_TYPE_LIMIT = 12


def _shorten_relation_type(text: str, limit: int = _RELATION_TYPE_LIMIT) -> str:
    """把人物关系描述压缩成简短的关系类型

    `Character.relationships` 里存的是自然语言描述（如"同门师妹，关系很好"），
    直接当作关系类型会导致无法按类型查询，这里截取出"同门师妹"这类短标签。
    """
    cleaned = text.strip()

    for separator in _RELATION_SEPARATORS:
        if separator in cleaned:
            cleaned = cleaned.split(separator)[0].strip()

    if len(cleaned) > limit:
        cleaned = cleaned[:limit]

    return cleaned or "相关"


class Entity(BaseModel):
    """图谱中的实体节点"""

    id: str = Field(default_factory=lambda: _new_id("ent"), description="实体唯一 id")
    name: str = Field(..., description="实体名称")
    type: str = Field("concept", description="实体类型")
    aliases: List[str] = Field(default_factory=list, description="别名，用于指代消歧")
    attributes: Dict[str, str] = Field(default_factory=dict, description="附加属性")
    world: str = Field("", description="所属世界")


class Relation(BaseModel):
    """图谱中的关系边

    小说中的关系会随时间演化（先敌后友、先师后仇），因此边带 `chapter`
    与 `valid_from` / `valid_to`，用于表达关系的生效区间。
    """

    id: str = Field(default_factory=lambda: _new_id("rel"), description="关系唯一 id")
    source: str = Field(..., description="源实体 id")
    target: str = Field(..., description="目标实体 id")
    type: str = Field(..., description="关系类型，如 师徒 / 敌对 / 位于 / 参与")
    description: str = Field("", description="关系描述")
    confidence: float = Field(1.0, ge=0.0, le=1.0, description="置信度，低值需要人工确认")
    chapter: Optional[str] = Field(None, description="该关系出现的章节或时间点")
    valid_from: Optional[str] = Field(None, description="关系生效起点")
    valid_to: Optional[str] = Field(None, description="关系失效终点")
    source_ref: str = Field("", description="溯源：来自哪段文本或哪次生成，便于纠错")


class KnowledgeGraph:
    """轻量知识图谱存储

    使用内存中的邻接结构，不引入图数据库，保证 `pip install` 后可直接运行。
    小说体量（数千实体、数万关系）下纯 Python 实现完全够用。
    """

    def __init__(self) -> None:
        self.entities: Dict[str, Entity] = {}
        self.relations: Dict[str, Relation] = {}
        # 归一化名称 / 别名 -> 实体 id
        self._name_index: Dict[str, str] = {}

    # ------------------------------------------------------------------
    # 实体
    # ------------------------------------------------------------------

    def add_entity(self, entity: Entity) -> str:
        """新增或更新实体，并重建其名称索引"""
        if entity.id in self.entities:
            self._drop_name_index(entity.id)

        self.entities[entity.id] = entity
        self._index_entity(entity)
        return entity.id

    def create_entity(
        self,
        name: str,
        type: str = "concept",
        aliases: Optional[List[str]] = None,
        attributes: Optional[Dict[str, str]] = None,
        world: str = "",
    ) -> Entity:
        """按字段创建实体，返回创建后的实例（便于拿 id）"""
        entity = Entity(
            name=name,
            type=type,
            aliases=aliases or [],
            attributes=attributes or {},
            world=world,
        )
        self.add_entity(entity)
        return entity

    def get_entity(self, name_or_id: str) -> Optional[Entity]:
        """按 id、名称或别名查找实体"""
        if not name_or_id:
            return None

        if name_or_id in self.entities:
            return self.entities[name_or_id]

        entity_id = self._name_index.get(_normalize_name(name_or_id))
        if entity_id:
            return self.entities.get(entity_id)

        return None

    def remove_entity(self, name_or_id: str) -> bool:
        """删除实体，并级联删除与它相关的所有关系"""
        entity = self.get_entity(name_or_id)
        if not entity:
            return False

        for relation in list(self.relations.values()):
            if relation.source == entity.id or relation.target == entity.id:
                del self.relations[relation.id]

        self._drop_name_index(entity.id)
        del self.entities[entity.id]
        return True

    def list_entities(self, type: Optional[str] = None, world: Optional[str] = None) -> List[Entity]:
        """列出实体，可按类型与世界过滤"""
        entities = list(self.entities.values())

        if type:
            entities = [entity for entity in entities if entity.type == type]
        if world:
            entities = [entity for entity in entities if entity.world == world]

        return entities

    def add_alias(self, name_or_id: str, alias: str) -> bool:
        """为实体追加别名，用于指代消歧（如"师尊" -> 玄机子）"""
        entity = self.get_entity(name_or_id)
        if not entity or not alias.strip():
            return False

        if alias not in entity.aliases:
            entity.aliases.append(alias)

        self._name_index[_normalize_name(alias)] = entity.id
        return True

    # ------------------------------------------------------------------
    # 关系
    # ------------------------------------------------------------------

    def add_relation(self, relation: Relation) -> str:
        """新增关系，要求两端实体都已存在"""
        if relation.source not in self.entities:
            raise ValueError(f"源实体不存在: {relation.source}")
        if relation.target not in self.entities:
            raise ValueError(f"目标实体不存在: {relation.target}")

        self.relations[relation.id] = relation
        return relation.id

    def add_fact(
        self,
        source: str,
        type: str,
        target: str,
        auto_create: bool = True,
        **fields: Any,
    ) -> str:
        """按名称新增事实，返回关系 id

        抽取流水线直接给出实体名称，这里负责解析到实体；找不到时默认自动
        创建占位实体，避免有用的关系被静默丢弃。
        """
        source_entity = self.get_entity(source)
        target_entity = self.get_entity(target)

        if source_entity is None and not auto_create:
            raise ValueError(f"源实体不存在: {source}")
        if target_entity is None and not auto_create:
            raise ValueError(f"目标实体不存在: {target}")

        if source_entity is None:
            source_entity = self.create_entity(
                source, type=fields.pop("source_type", "concept")
            )
        if target_entity is None:
            target_entity = self.create_entity(
                target, type=fields.pop("target_type", "concept")
            )

        relation = Relation(
            source=source_entity.id,
            target=target_entity.id,
            type=type,
            **fields,
        )
        return self.add_relation(relation)

    def get_relations(
        self,
        source: Optional[str] = None,
        target: Optional[str] = None,
        type: Optional[str] = None,
    ) -> List[Relation]:
        """查询关系，三个条件都是可选的

        传入了条件但解析不到对应实体时返回空列表，而不是静默忽略该条件，
        避免调用方把"查不到"误读成"全部命中"。
        """
        relations = list(self.relations.values())

        if source is not None:
            source_id = self._resolve_id(source)
            if source_id is None:
                return []
            relations = [relation for relation in relations if relation.source == source_id]

        if target is not None:
            target_id = self._resolve_id(target)
            if target_id is None:
                return []
            relations = [relation for relation in relations if relation.target == target_id]

        if type:
            relations = [relation for relation in relations if relation.type == type]

        return relations

    def remove_relation(self, relation_id: str) -> bool:
        if relation_id not in self.relations:
            return False

        del self.relations[relation_id]
        return True

    # ------------------------------------------------------------------
    # 查询与遍历
    # ------------------------------------------------------------------

    def neighbors(self, name_or_id: str, depth: int = 1) -> List[Entity]:
        """按广度优先返回 depth 跳以内的邻居实体，不含自身，按距离升序"""
        entity = self.get_entity(name_or_id)
        if not entity or depth < 1:
            return []

        visited = {entity.id}
        queue = deque([(entity.id, 0)])
        found: List[Entity] = []

        while queue:
            current_id, current_depth = queue.popleft()
            if current_depth >= depth:
                continue

            for relation in self._relations_of(current_id):
                next_id = (
                    relation.target if relation.source == current_id else relation.source
                )
                if next_id in visited:
                    continue

                visited.add(next_id)
                found.append(self.entities[next_id])
                queue.append((next_id, current_depth + 1))

        return found

    def related_facts(self, name_or_id: str, depth: int = 1) -> List[str]:
        """把与某实体相关的事实转成人类可读文本，可直接拼进 Prompt

        depth 表示包含几跳内实体"直接参与"的事实：depth=1 只取该实体自身的
        关系，depth=2 会额外包含其邻居之间的关系。
        """
        entity = self.get_entity(name_or_id)
        if not entity:
            return []

        scope = {entity.id}
        if depth >= 2:
            scope |= {item.id for item in self.neighbors(entity.id, depth - 1)}

        facts: List[str] = []

        for relation in self.relations.values():
            if relation.source not in scope and relation.target not in scope:
                continue

            facts.append(self._format_relation(relation))

        return facts

    def find_path(self, source: str, target: str) -> Optional[List[str]]:
        """返回两个实体之间的最短路径（实体 id 列表），不连通时返回 None"""
        start = self.get_entity(source)
        end = self.get_entity(target)
        if not start or not end:
            return None

        if start.id == end.id:
            return [start.id]

        previous: Dict[str, str] = {start.id: start.id}
        queue = deque([start.id])

        while queue:
            current_id = queue.popleft()

            for relation in self._relations_of(current_id):
                next_id = (
                    relation.target if relation.source == current_id else relation.source
                )
                if next_id in previous:
                    continue

                previous[next_id] = current_id
                if next_id == end.id:
                    return self._build_path(previous, start.id, end.id)

                queue.append(next_id)

        return None

    def entities_mentioned_in(self, text: str) -> List[Entity]:
        """找出文本中提及的已知实体，长名称优先，避免子串误命中"""
        if not text:
            return []

        candidates = sorted(self.entities.values(), key=lambda item: len(item.name), reverse=True)
        mentioned: List[Entity] = []
        seen = set()

        for entity in candidates:
            if entity.id in seen:
                continue

            names = [entity.name, *entity.aliases]
            if any(name and name in text for name in names):
                mentioned.append(entity)
                seen.add(entity.id)

        return mentioned

    def get_relevant_context(self, text: str, depth: int = 2, limit: int = 8) -> str:
        """按文本中提及的实体召回图谱事实，返回可直接拼进 Prompt 的上下文"""
        mentioned = self.entities_mentioned_in(text)
        if not mentioned:
            return "无相关图谱事实"

        facts: List[str] = []
        seen = set()

        for entity in mentioned:
            for fact in self.related_facts(entity.id, depth=depth):
                if fact in seen:
                    continue
                facts.append(fact)
                seen.add(fact)
                if len(facts) >= limit:
                    break
            if len(facts) >= limit:
                break

        if not facts:
            return "无相关图谱事实"

        graph_summary = "相关图谱事实：\n"
        for index, fact in enumerate(facts, 1):
            graph_summary += f"{index}. {fact}\n"
        return graph_summary

    def sync_from_managers(
        self,
        world_manager: Any,
        character_manager: Any,
        chapter: Optional[str] = None,
    ) -> Dict[str, int]:
        """把 `WorldManager` 与 `CharacterManager` 中的已有数据同步进图谱

        这里不导入两个 Manager，只依赖它们的公开方法，避免模块循环依赖，
        也让本方法可以直接用测试替身验证。

        同步规则：

        - 世界 -> `location` 实体
        - 人物 -> `character` 实体，并建立「人物 -位于-> 所属世界」
        - `Character.relationships` -> 真正的边，如 `{"苏璃": "同门"}` 变成
          `林越 -同门-> 苏璃`

        可以重复调用：已存在的实体会被复用，已存在的关系会被跳过。
        返回本次新增的实体数与关系数。
        """
        added_entities = 0
        added_relations = 0

        # 第一遍只建实体：否则处理关系时 add_fact() 会把尚未建出的人物
        # 自动创建成 concept 类型，导致人物类型错误
        for world_name in world_manager.list_worlds():
            world = world_manager.get_world(world_name)
            if not world:
                continue

            if self.get_entity(world.name) is None:
                self.create_entity(world.name, type="location", world=world.name)
                added_entities += 1

        for character_name in character_manager.list_characters():
            character = character_manager.get_character(character_name)
            if not character:
                continue

            if self.get_entity(character.name) is None:
                self.create_entity(
                    character.name, type="character", world=character.world
                )
                added_entities += 1

        # 第二遍建关系：此时主体都已存在，只有真正未知的名字才会被自动创建
        for character_name in character_manager.list_characters():
            character = character_manager.get_character(character_name)
            if not character:
                continue

            if character.world:
                if self.add_fact_once(
                    character.name, "位于", character.world, chapter=chapter, source_ref="sync"
                ):
                    added_relations += 1

            for other_name, relation_text in character.relationships.items():
                relation_type = _shorten_relation_type(str(relation_text))
                if self.add_fact_once(
                    character.name,
                    relation_type,
                    str(other_name),
                    description=str(relation_text),
                    chapter=chapter,
                    source_ref="sync",
                ):
                    added_relations += 1

        return {"entities": added_entities, "relations": added_relations}

    def add_fact_once(self, source: str, type: str, target: str, **fields: Any) -> bool:
        """新增关系，若相同的 source / type / target 已存在则跳过

        返回是否真正新增。同步与自动抽取都会用到它，避免同一条事实被
        不同来源重复写入图谱（例如人物字段里已有"师徒"，抽取又得到一次）。
        """
        if self.get_relations(source=source, target=target, type=type):
            return False

        self.add_fact(source, type, target, **fields)
        return True

    def stats(self) -> Dict[str, Any]:
        """图谱规模统计，供 UI 展示与测试断言"""
        by_type: Dict[str, int] = {}
        for entity in self.entities.values():
            by_type[entity.type] = by_type.get(entity.type, 0) + 1

        return {
            "entities": len(self.entities),
            "relations": len(self.relations),
            "entities_by_type": by_type,
        }

    # ------------------------------------------------------------------
    # 序列化
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, List[Dict[str, Any]]]:
        """导出为可 JSON 序列化的字典"""
        return {
            "entities": [entity.model_dump() for entity in self.entities.values()],
            "relations": [relation.model_dump() for relation in self.relations.values()],
        }

    def replace_with(self, graph: "KnowledgeGraph") -> None:
        """用另一个图谱的内容整体替换自身

        替换而非新建对象，保证 `StorageManager`、`st.session_state` 等持有者
        拿到的始终是同一个实例。读档时使用。
        """
        self.entities = graph.entities
        self.relations = graph.relations
        self._name_index = graph._name_index

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "KnowledgeGraph":
        """从字典恢复图谱；传入空值时返回空图谱，保证旧存档可加载"""
        graph = cls()

        if not data:
            return graph

        for entity_data in data.get("entities", []):
            try:
                graph.add_entity(Entity(**entity_data))
            except Exception as error:
                print(f"警告: 实体加载失败, 数据: {entity_data}, 错误: {error}")

        for relation_data in data.get("relations", []):
            try:
                relation = Relation(**relation_data)
            except Exception as error:
                print(f"警告: 关系加载失败, 数据: {relation_data}, 错误: {error}")
                continue

            # 关系引用了不存在的实体时直接丢弃，避免出现悬空边
            try:
                graph.add_relation(relation)
            except ValueError as error:
                print(f"警告: 跳过悬空关系, 错误: {error}")

        return graph

    # ------------------------------------------------------------------
    # 内部辅助
    # ------------------------------------------------------------------

    def _index_entity(self, entity: Entity) -> None:
        self._name_index[_normalize_name(entity.name)] = entity.id
        for alias in entity.aliases:
            if alias.strip():
                self._name_index[_normalize_name(alias)] = entity.id

    def _drop_name_index(self, entity_id: str) -> None:
        """清理某个实体的全部名称索引"""
        entity = self.entities.get(entity_id)
        if not entity:
            return

        names = [entity.name, *entity.aliases]
        for name in names:
            if _normalize_name(name) in self._name_index:
                del self._name_index[_normalize_name(name)]

    def _resolve_id(self, name_or_id: str) -> Optional[str]:
        entity = self.get_entity(name_or_id)
        return entity.id if entity else None

    def _relations_of(self, entity_id: str) -> List[Relation]:
        return [
            relation
            for relation in self.relations.values()
            if relation.source == entity_id or relation.target == entity_id
        ]

    def _format_relation(self, relation: Relation) -> str:
        source = self.entities.get(relation.source)
        target = self.entities.get(relation.target)
        source_name = source.name if source else relation.source
        target_name = target.name if target else relation.target

        fact = f"{source_name} -[{relation.type}]-> {target_name}"
        if relation.description:
            fact += f"（{relation.description}）"
        if relation.chapter:
            fact += f" @ {relation.chapter}"
        return fact

    @staticmethod
    def _build_path(previous: Dict[str, str], start_id: str, end_id: str) -> List[str]:
        path = [end_id]
        while path[-1] != start_id:
            path.append(previous[path[-1]])
        return list(reversed(path))
