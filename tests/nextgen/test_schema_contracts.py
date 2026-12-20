import json
from dataclasses import fields
from pathlib import Path

from lcse_nextgen.sir import SIRModule, RuleProtocolRequest, SIR_VERSION

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas"

def load(name):
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))

def assert_dataclass_contract(schema, model):
    expected = {field.name for field in fields(model)}
    assert set(schema["properties"]) == expected
    assert set(schema["required"]) == expected

def test_sir_schema_matches_runtime_dataclass_exactly():
    schema = load("sir.schema.json")
    assert_dataclass_contract(schema, SIRModule)
    assert schema["properties"]["sir_version"]["const"] == SIR_VERSION

def test_rule_protocol_schema_matches_runtime_dataclass_exactly():
    schema = load("rule_protocol.schema.json")
    assert_dataclass_contract(schema, RuleProtocolRequest)
    assert schema["properties"]["protocol_version"]["const"] == "2.0.0"

def test_sir_02_draft_is_versioned_separately_from_runtime():
    schema = load("sir-0.2-draft.schema.json")
    assert schema["properties"]["sir_version"]["const"] == "LCSE-SIR/0.2.0"
    assert schema["$id"] != load("sir.schema.json")["$id"]

def test_sir_structure_contract_exposes_orthogonal_structure_axes():
    item = load("sir.schema.json")["properties"]["structures"]["items"]
    ref = item["properties"]["ref"]
    assert ref["properties"]["static_dynamic"]["enum"] == ["STATIC","DYNAMIC"]
    assert ref["properties"]["temporal_type"]["enum"] == ["NON_TEMPORAL","TEMPORAL_BOUND"]
    assert {"static_dynamic","temporal_type"}.issubset(set(ref["required"]))
