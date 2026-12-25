from dataclasses import replace
from lcse_nextgen.structure_information_taxonomy import *
def test_registry_has_24_types_in_four_meta_classes():
 r=StructureInformationTaxonomyRegistry()
 assert len(r.definitions)==24 and len({x.type for x in r.definitions})==24
 assert {x.meta_class for x in r.definitions}==set(StructureInformationMetaClass)
 assert sum(len(r.types_for(m)) for m in StructureInformationMetaClass)==24
def test_registry_digest_is_stable_and_source_mapped():
 assert StructureInformationTaxonomyRegistry().registry_digest==StructureInformationTaxonomyRegistry().registry_digest
 assert all(x.source_page.startswith("SRC-001:") for x in StructureInformationTaxonomyRegistry().definitions)
def test_classification_keeps_static_dynamic_and_time_as_independent_axes():
 x=StructureInformationClassification("s","t","a"*64,(StructureInformationType.DYNAMIC_SYSTEM,StructureInformationType.NON_TEMPORAL,StructureInformationType.SAME_RANK))
 assert x.validate()==()
def test_classification_supports_selective_five_element_completion():
 x=StructureInformationClassification("s","t","a"*64,(StructureInformationType.SAME_RANK,),("boundary","internal_rules"),("intrinsic_properties",),("facts_and_situations",))
 assert x.validate()==()
 assert "STRUCTURE_INFORMATION_ELEMENT_BOTH_RELEVANT_AND_EXCLUDED" in replace(x,excluded_element_refs=("boundary",)).validate()
def test_duplicate_type_rejected():
 x=StructureInformationClassification("s","t","a"*64,(StructureInformationType.SAME_RANK,StructureInformationType.SAME_RANK))
 assert "STRUCTURE_INFORMATION_TYPE_DUPLICATE" in x.validate()
