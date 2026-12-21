import json
import os
import sys

import pytest

from lcse_nextgen.evidence import ClaimRecord
from lcse_nextgen.open_domain import OpenDomainRequest
from lcse_nextgen.subprocess_candidate_generator import SubprocessCandidateGenerator


def request(prompt="bounded request"):
    return OpenDomainRequest(
        request_id="request:subprocess",
        claim=ClaimRecord(
            "claim:subprocess", "subject:subprocess", "predicate:subprocess",
            "object:subprocess", "scope:subprocess", "sem:1",
        ),
        scope_id="scope:subprocess",
        prompt=prompt,
        max_candidates=2,
    )


def generator(script, **kwargs):
    return SubprocessCandidateGenerator(
        (sys.executable, "-c", script),
        environment={"PATH": os.defpath, "PYTHONIOENCODING": "utf-8"},
        memory_bytes=1024 * 1024 * 1024,
        **kwargs,
    )


def test_subprocess_candidate_generator_parses_typed_candidates():
    script = (
        "import json,sys; request=json.load(sys.stdin); "
        "print(json.dumps({'candidates':[{'candidate_id':'candidate:1',"
        "'kind':'structure','payload':{'name':'alpha'},'source_refs':[],"
        "'generator':'isolated','generator_version':'1','scope_id':request['scope_id']}]}))"
    )
    candidates = generator(script).generate(request())
    assert len(candidates) == 1
    assert candidates[0].candidate_id == "candidate:1"
    assert candidates[0].payload == {"name": "alpha"}
    assert candidates[0].scope_id == "scope:subprocess"


def test_subprocess_candidate_generator_enforces_output_byte_limit():
    script = "print('x' * 2048)"
    with pytest.raises(ValueError, match="SUBPROCESS_GENERATOR_OUTPUT_LIMIT_EXCEEDED"):
        generator(script, max_output_bytes=1024, max_file_bytes=4096).generate(request())


def test_subprocess_candidate_generator_kills_process_group_on_deadline():
    script = "import time; time.sleep(5)"
    with pytest.raises(TimeoutError, match="SUBPROCESS_GENERATOR_DEADLINE_EXCEEDED"):
        generator(script, timeout_seconds=0.1).generate(request())


def test_subprocess_candidate_generator_rejects_oversized_input():
    script = "pass"
    with pytest.raises(ValueError, match="SUBPROCESS_GENERATOR_INPUT_LIMIT_EXCEEDED"):
        generator(script, max_input_bytes=1024).generate(request(prompt="x" * 2000))


def test_subprocess_candidate_generator_rejects_candidate_count_over_budget():
    script = (
        "import json; print(json.dumps({'candidates':["
        "{'candidate_id':'candidate:1','kind':'x','payload':{},'source_refs':[],"
        "'generator':'g','generator_version':'1','scope_id':'scope:subprocess'},"
        "{'candidate_id':'candidate:2','kind':'x','payload':{},'source_refs':[],"
        "'generator':'g','generator_version':'1','scope_id':'scope:subprocess'},"
        "{'candidate_id':'candidate:3','kind':'x','payload':{},'source_refs':[],"
        "'generator':'g','generator_version':'1','scope_id':'scope:subprocess'}]}))"
    )
    with pytest.raises(ValueError, match="SUBPROCESS_GENERATOR_CANDIDATE_COUNT_INVALID"):
        generator(script).generate(request())


def test_subprocess_candidate_generator_rejects_duplicate_json_keys():
    script = "print(chr(123)+chr(34)+'candidates'+chr(34)+':[],'+chr(34)+'candidates'+chr(34)+':[]}')"
    with pytest.raises(ValueError, match="SUBPROCESS_GENERATOR_OUTPUT_INVALID_JSON"):
        generator(script).generate(request())


def test_subprocess_candidate_generator_rejects_candidate_scope_escape():
    script = (
        "import json; print(json.dumps({'candidates':[{'candidate_id':'candidate:1',"
        "'kind':'x','payload':{},'source_refs':[],'generator':'g',"
        "'generator_version':'1','scope_id':'scope:other'}]}))"
    )
    with pytest.raises(ValueError, match="SUBPROCESS_GENERATOR_CANDIDATE_SCOPE_MISMATCH"):
        generator(script).generate(request())


def test_subprocess_candidate_generator_kills_orphaned_descendants(tmp_path):
    marker = tmp_path / "orphaned-child.txt"
    child_code = f"import time; time.sleep(0.5); open({str(marker)!r}, 'w').write('escaped')"
    script = (
        "import subprocess,sys,json; "
        "subprocess.Popen([sys.executable,'-c'," + repr(child_code) + "]); "
        "print(json.dumps({'candidates':[]}))"
    )
    assert generator(script).generate(request()) == ()
    import time
    time.sleep(0.7)
    assert not marker.exists()
