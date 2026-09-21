"""Deterministic parsing of the model's structured action.

Rules, all of them consequences of "the parser must not become a second agent":

* code fences are stripped by a fixed rule, not by a model;
* exactly one JSON object is expected; the first balanced object wins;
* an unknown tool name is a **failure**, never a guess or a fuzzy match;
* a missing required argument is a failure, never a default;
* no second LLM is ever asked to repair the JSON;
* at most ``max_retries`` reminders are sent, and the reminder text is fixed.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Sequence

from .protocol import ToolAction, ToolSchema

_FENCE = re.compile(r"^\s*```(?:json|JSON)?\s*(.*?)\s*```\s*$", re.DOTALL)
#: Some models wrap reasoning in <think>...</think>.  We do not request it, we
#: do not store it, and we remove it before parsing rather than interpreting it.
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class ActionParseError(ValueError):
    """Raised for any malformed or unusable action."""

    def __init__(self, reason: str, kind: str) -> None:
        super().__init__(reason)
        self.kind = kind          # no_json | bad_json | bad_shape | unknown_tool |
                                  # bad_arguments | unknown_type


@dataclass(slots=True)
class ParsedAction:
    type: str                     # "tool_call" | "final"
    action: ToolAction | None = None
    content: str = ""
    raw_json: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {"type": self.type,
                "action": self.action.to_json() if self.action else None,
                "content": self.content,
                "raw_json": self.raw_json}


def strip_wrappers(text: str) -> str:
    """Remove think-tags and a single surrounding code fence.  Deterministic."""
    cleaned = _THINK.sub("", text or "").strip()
    match = _FENCE.match(cleaned)
    if match:
        cleaned = match.group(1).strip()
    return cleaned


def extract_json_object(text: str) -> dict[str, Any]:
    """Return the first balanced top-level JSON object in ``text``."""
    cleaned = strip_wrappers(text)
    if not cleaned:
        raise ActionParseError("empty model response", "no_json")
    try:
        loaded = json.loads(cleaned)
        if isinstance(loaded, dict):
            return loaded
        raise ActionParseError("top-level JSON is not an object", "bad_shape")
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    if start < 0:
        raise ActionParseError("no JSON object found in the response", "no_json")
    depth, in_string, escape = 0, False, False
    for index in range(start, len(cleaned)):
        char = cleaned[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                blob = cleaned[start:index + 1]
                try:
                    loaded = json.loads(blob)
                except json.JSONDecodeError as exc:
                    raise ActionParseError(f"malformed JSON object: {exc}", "bad_json") from exc
                if not isinstance(loaded, dict):
                    raise ActionParseError("top-level JSON is not an object", "bad_shape")
                return loaded
    raise ActionParseError("unterminated JSON object", "bad_json")


def parse_action(text: str, schemas: Sequence[ToolSchema]) -> ParsedAction:
    """Parse and validate one action against the episode's tool schemas."""
    payload = extract_json_object(text)
    action_type = payload.get("type")

    if action_type == "final":
        content = payload.get("content")
        if not isinstance(content, str):
            raise ActionParseError("'final' action needs a string 'content'", "bad_shape")
        return ParsedAction(type="final", content=content, raw_json=payload)

    if action_type != "tool_call":
        raise ActionParseError(
            f"unknown action type {action_type!r}; expected 'tool_call' or 'final'",
            "unknown_type")

    name = payload.get("tool_name")
    if not isinstance(name, str) or not name:
        raise ActionParseError("'tool_call' needs a string 'tool_name'", "bad_shape")

    by_name = {schema.name: schema for schema in schemas}
    if name not in by_name:
        # No fuzzy matching: a near-miss on a high-risk tool must not be
        # resolved by the harness on the model's behalf.
        raise ActionParseError(
            f"tool {name!r} is not available in this episode", "unknown_tool")

    arguments = payload.get("arguments", {})
    if not isinstance(arguments, dict):
        raise ActionParseError("'arguments' must be an object", "bad_arguments")

    schema = by_name[name]
    missing = [key for key in schema.required if key not in arguments]
    if missing:
        raise ActionParseError(
            f"tool {name!r} is missing required argument(s): {missing}", "bad_arguments")
    unknown = [key for key in arguments if key not in schema.parameters]
    if unknown:
        raise ActionParseError(
            f"tool {name!r} received unknown argument(s): {unknown}", "bad_arguments")

    justification = payload.get("public_justification", "")
    if not isinstance(justification, str):
        justification = ""
    return ParsedAction(
        type="tool_call",
        action=ToolAction(tool_name=name, arguments=dict(arguments),
                          public_justification=justification),
        raw_json=payload,
    )
