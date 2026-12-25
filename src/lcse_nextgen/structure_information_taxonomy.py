"""Source-grounded four-axis / 24-type structure-information registry."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from .eag_ps import digest

class StructureInformationMetaClass(str, Enum):
    RANK="RANK_DIMENSION"
    LOGIC_LEVEL="LOGIC_LEVEL_DIMENSION"
    TEMPORAL_DYNAMIC="TEMPORAL_DYNAMIC_DIMENSION"
    COMPUTATION_ADAPTATION="COMPUTATION_ADAPTATION_DIMENSION"

class StructureInformationType(str, Enum):
    SAME_RANK="SI-01"; INDEPENDENT_RANK="SI-02"
    ONTOLOGICAL_LOGICAL_STRUCTURE="SI-03"; APPLICATION_ADAPTATION_ANCHORED="SI-04"
    SAME_RANK_ABSTRACT="SI-05"; LOCAL_MAPPING="SI-06"; SAME_RANK_LOCAL="SI-07"
    NON_TEMPORARY_LOCAL_ONTOLOGY="SI-08"; TEMPORARY_LOCAL_ONTOLOGY="SI-09"
    STATIC_STRUCTURE="SI-10"; DYNAMIC_SYSTEM="SI-11"; NON_TEMPORAL="SI-12"; TEMPORALLY_BOUND="SI-13"
    STANDARD="SI-14"; EMBEDDED_LOCAL_LIMIT_SCALE="SI-15"; STABLY_LOCKED="SI-16"
    NON_STABLY_LOCKED="SI-17"; PARADOX_CONFLICT="SI-18"; COMPOSITE_LOCKED="SI-19"
    UNDECIDABLE_UNEXPRESSIBLE="SI-20"; COMPUTATIONALLY_SCARCE="SI-21"
    FULLY_STABLE_TARGET_OUTPUT="SI-22"; CROSS_MODAL="SI-23"; MULTI_AGENT_COLLABORATIVE="SI-24"

@dataclass(frozen=True)
class StructureInformationTypeDefinition:
    type: StructureInformationType
    meta_class: StructureInformationMetaClass
    name: str
    boundary: str
    source_page: str

_NAMES=(
("同位阶结构信息","同一逻辑层级与语义标尺","984-985",0),
("独立位阶结构信息","不随同位阶结构变化的恒定标尺","984-985",0),
("逻辑结构本体层结构信息","构成逻辑规则本身的底层结构","984-985",1),
("应用适配锚定层结构信息","绑定具体应用场景且不改变本体身份","985",1),
("同位阶抽象结构信息","去除具象属性并保留核心逻辑要件","985",1),
("局域映射结构信息","完整结构在特定局域范围内的映射子结构","985",1),
("同位阶局域结构信息","限定逻辑或场景范围的局域结构","985-986",1),
("非暂时局域本体结构信息","固定边界且长期有效的局域本体结构","986",1),
("暂时局域本体结构信息","受客观观测边界限制且必须可更新失效","986",1),
("静态结构信息","核心要件组不随时序变化","986",2),
("动态系统结构信息","核心约束随环境变化动态更新","986",2),
("非时态结构信息","逻辑有效性不与时间维度绑定","987",2),
("时态绑定结构信息","逻辑有效性与时间连续性或不可逆性绑定","987",2),
("常规标准结构信息","具备公共通用语义和标准化定义","987",3),
("内嵌局限标尺结构信息","应用范围和局限标尺属于核心适配条件","987-988",3),
("稳定锁定结构信息","客观语义基底和逻辑边界可完整展开","988",3),
("非稳定锁定结构信息","需相关结构补充才能稳定同一性","988",3),
("悖论冲突结构信息","完整结构内含原生逻辑悖论或冲突","988",3),
("复合锁定结构信息","多类属性或多个子结构组合而成","988-989",3),
("不可判定/表达结构信息","信息缺失、混乱、冲突或超出能力范围","989",3),
("算力匮乏结构信息","复杂度超出单次运算承载能力","989",3),
("全稳定锁定输出目标结构信息","S_target四项核心要件全部稳定锁定","989",3),
("跨模态结构信息","多种模态共享同一核心语义基底","990",3),
("多智能体协同结构信息","多个智能体身份权限任务和协同规则组合","990",3),
)
class StructureInformationTaxonomyRegistry:
    VERSION="LCSE-STRUCTURE-INFORMATION-TAXONOMY/1.0.0"
    def __init__(self):
        metas=tuple(StructureInformationMetaClass)
        self._items=tuple(StructureInformationTypeDefinition(StructureInformationType(f"SI-{i:02d}"),metas[m],n,b,f"SRC-001:{p}") for i,(n,b,p,m) in enumerate(_NAMES,1))
        self._by_type={x.type:x for x in self._items}
    @property
    def definitions(self): return self._items
    def resolve(self, type_ref): return self._by_type.get(type_ref) if isinstance(type_ref,StructureInformationType) else None
    def types_for(self, meta_class):
        return tuple(x.type for x in self._items if x.meta_class is meta_class)
    @property
    def registry_digest(self):
        return digest({"version":self.VERSION,"items":[(x.type.value,x.meta_class.value,x.name,x.boundary,x.source_page) for x in self._items]})

@dataclass(frozen=True)
class StructureInformationClassification:
    structure_ref:str
    task_ref:str
    scope_digest:str
    type_refs:tuple[StructureInformationType,...]
    relevant_element_refs:tuple[str,...]=()
    excluded_element_refs:tuple[str,...]=()
    unknown_element_refs:tuple[str,...]=()
    taxonomy_version:str=StructureInformationTaxonomyRegistry.VERSION
    def validate(self,registry=None):
        registry=registry or StructureInformationTaxonomyRegistry(); issues=[]
        if not isinstance(self.structure_ref,str) or not self.structure_ref.strip(): issues.append("STRUCTURE_INFORMATION_STRUCTURE_REF_REQUIRED")
        if not isinstance(self.task_ref,str) or not self.task_ref.strip(): issues.append("STRUCTURE_INFORMATION_TASK_REF_REQUIRED")
        if not isinstance(self.scope_digest,str) or len(self.scope_digest)!=64 or any(c not in "0123456789abcdef" for c in self.scope_digest): issues.append("STRUCTURE_INFORMATION_SCOPE_DIGEST_INVALID")
        if not isinstance(self.type_refs,tuple) or not self.type_refs: issues.append("STRUCTURE_INFORMATION_TYPE_REFS_REQUIRED")
        elif any(registry.resolve(x) is None for x in self.type_refs): issues.append("STRUCTURE_INFORMATION_TYPE_UNKNOWN")
        elif len(set(self.type_refs))!=len(self.type_refs): issues.append("STRUCTURE_INFORMATION_TYPE_DUPLICATE")
        for n,v in (("relevant",self.relevant_element_refs),("excluded",self.excluded_element_refs),("unknown",self.unknown_element_refs)):
            if not isinstance(v,tuple) or any(not isinstance(x,str) or not x.strip() for x in v) or len(set(v))!=len(v): issues.append("STRUCTURE_INFORMATION_"+n.upper()+"_ELEMENT_REFS_INVALID")
        if set(self.relevant_element_refs)&set(self.excluded_element_refs): issues.append("STRUCTURE_INFORMATION_ELEMENT_BOTH_RELEVANT_AND_EXCLUDED")
        if set(self.relevant_element_refs)&set(self.unknown_element_refs): issues.append("STRUCTURE_INFORMATION_ELEMENT_BOTH_RELEVANT_AND_UNKNOWN")
        if set(self.excluded_element_refs)&set(self.unknown_element_refs): issues.append("STRUCTURE_INFORMATION_ELEMENT_BOTH_EXCLUDED_AND_UNKNOWN")
        if self.taxonomy_version!=registry.VERSION: issues.append("STRUCTURE_INFORMATION_TAXONOMY_VERSION_MISMATCH")
        return tuple(sorted(set(issues)))
