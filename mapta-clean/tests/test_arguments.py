"""Tool arguments arrive malformed often enough that recovery is a feature."""

import pytest

from mapta.application import decode_tool_arguments
from mapta.application.arguments import coerce_tool_arguments, split_leaked_parameters


def test_plain_json():
    assert decode_tool_arguments('{"command": "ls"}') == {"command": "ls"}


def test_empty_payloads_mean_no_arguments():
    assert decode_tool_arguments(None) == {}
    assert decode_tool_arguments("") == {}


def test_mapping_passes_through():
    assert decode_tool_arguments({"a": 1}) == {"a": 1}


def test_markdown_fence_is_stripped():
    assert decode_tool_arguments('```json\n{"a": 1}\n```') == {"a": 1}


def test_raw_newlines_inside_strings():
    assert decode_tool_arguments('{"code": "a\nb"}') == {"code": "a\nb"}


def test_trailing_garbage_is_ignored():
    assert decode_tool_arguments('{"a": 1} {"b": 2}') == {"a": 1}


def test_double_encoded_json():
    assert decode_tool_arguments('"{\\"a\\": 1}"') == {"a": 1}


def test_unusable_payload_raises():
    with pytest.raises(ValueError):
        decode_tool_arguments("not json at all")


def test_non_object_json_raises():
    with pytest.raises(ValueError):
        decode_tool_arguments("[1, 2, 3]")


# --- recovery of the malformations seen in real runs ---------------------


def test_python_literals_are_recovered():
    """`None`/`True`/`False` are the single most common cause of a failed call."""
    assert decode_tool_arguments('{"command": "ls", "timeout": None}') == {
        "command": "ls",
        "timeout": None,
    }
    assert decode_tool_arguments('{"command": "ls", "detach": True}')["detach"] is True


def test_single_quoted_payloads_are_recovered():
    assert decode_tool_arguments("{'command': 'ls -la'}") == {"command": "ls -la"}


def test_trailing_commas_are_recovered():
    assert decode_tool_arguments('{"command": "ls",}') == {"command": "ls"}


def test_prose_before_the_object_is_skipped():
    assert decode_tool_arguments('Here you go: {"command": "ls"}') == {"command": "ls"}


def test_literal_eval_never_executes_anything():
    with pytest.raises(ValueError):
        decode_tool_arguments('{"command": __import__("os").system("touch /tmp/pwned")}')


def test_a_value_cut_in_half_is_never_completed():
    """Closing the string would hand `rm -rf /tmp/x` to the shell instead."""
    with pytest.raises(ValueError):
        decode_tool_arguments('{"command": "rm -rf /tmp/scratch/sub')


def test_a_half_written_value_is_dropped_not_guessed():
    # The complete member survives; the truncated one is discarded, so the
    # caller sees a missing argument rather than a shortened one.
    assert decode_tool_arguments('{"limit": 5, "command": "rm -rf /tmp/scratch/sub') == {
        "limit": 5
    }


# --- a parameter boundary the gateway missed -------------------------------

_PROPS = {
    "vulnerability_type": {"type": "string"},
    "description": {"type": "string"},
    "impact": {"type": "string"},
    "attacker_delivery": {"type": "string"},
    "evidence": {"type": "string"},
}


def test_a_parameter_absorbed_into_the_value_before_it_is_recovered():
    sent = {
        "vulnerability_type": "XXE",
        "description": (
            "The connector parses DOCTYPE external entities server-side."
            "</description>\n<parameter=impact>data_access"
        ),
        "attacker_delivery": "An unauthenticated attacker POSTs a crafted SOAP envelope.",
    }
    repaired = split_leaked_parameters(sent, _PROPS)
    assert repaired["impact"] == "data_access"
    assert repaired["description"] == "The connector parses DOCTYPE external entities server-side."
    assert repaired["attacker_delivery"] == sent["attacker_delivery"]


def test_several_absorbed_parameters_are_all_recovered():
    sent = {
        "description": (
            "union based</description>\n"
            "<parameter=impact>data_access</parameter>\n"
            "<parameter=attacker_delivery>a link the victim opens</parameter>\n"
            "</function>"
        ),
    }
    repaired = split_leaked_parameters(sent, _PROPS)
    assert repaired["description"] == "union based"
    assert repaired["impact"] == "data_access"
    assert repaired["attacker_delivery"] == "a link the victim opens"


def test_an_undeclared_name_leaves_the_whole_value_alone():
    quoted = "the page emits <parameter=foo>1</parameter> from its own template"
    assert split_leaked_parameters({"description": quoted}, _PROPS) == {"description": quoted}


def test_a_name_that_was_also_sent_properly_is_never_overwritten():
    sent = {
        "description": "body</description>\n<parameter=impact>state_change",
        "impact": "data_access",
    }
    assert split_leaked_parameters(sent, _PROPS) == sent


def test_evidence_keeps_the_closing_tags_that_are_its_own():
    sent = {
        "evidence": "reflected sink: <script>alert(1)</script>",
        "description": "body</description>\n<parameter=impact>data_access",
    }
    repaired = split_leaked_parameters(sent, _PROPS)
    assert repaired["evidence"] == "reflected sink: <script>alert(1)</script>"
    assert repaired["impact"] == "data_access"


def test_a_clean_call_is_returned_untouched():
    sent = {"description": "nothing to repair", "impact": "data_access"}
    assert split_leaked_parameters(sent, _PROPS) == sent


def test_the_repair_runs_before_the_required_check():
    coerced = coerce_tool_arguments(
        {"properties": _PROPS},
        {
            "vulnerability_type": "XXE",
            "description": "parses external entities</description>\n<parameter=impact>data_access",
        },
        required=frozenset({"vulnerability_type", "description", "impact"}),
    )
    assert coerced["impact"] == "data_access"
