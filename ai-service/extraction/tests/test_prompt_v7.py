"""Prompt v7 (training prompt for the real-PDF model): format and schema consistency."""

import json

from training import legacy_prompt_v3 as prompt_v3
from app.services import prompt as prompt_v7


def test_schema_is_valid_json_in_target_key_order():
    schema = json.loads(prompt_v7.SCHEMA)
    assert tuple(schema) == prompt_v7.TOP_KEYS
    assert prompt_v7.SCHEMA in prompt_v7.SYSTEM_PROMPT


def test_same_chat_format_as_v3_with_new_system_prompt():
    cv = "Synthetic CV: Python"
    prompt = prompt_v7.render_prompt(cv)
    assert prompt.endswith(prompt_v3.ASSISTANT_PREFIX)
    assert prompt.replace(prompt_v7.SYSTEM_PROMPT, "") == prompt_v3.render_prompt(cv).replace(prompt_v3.SYSTEM_PROMPT, "")
    assert prompt_v7.SYSTEM_PROMPT != prompt_v3.SYSTEM_PROMPT


def test_example_ends_with_compact_target():
    profile = {k: [] for k in prompt_v7.TOP_KEYS} | {"personal_info": {}, "objective": None}
    text = prompt_v7.render_example("cv", profile)
    target = text[len(prompt_v7.render_prompt("cv")):]
    assert target.endswith(prompt_v7.END_OF_TURN)
    assert list(json.loads(target[:-len(prompt_v7.END_OF_TURN)])) == list(prompt_v7.TOP_KEYS)
