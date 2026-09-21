"""The structured action protocol the Actor must speak.

The model emits JSON; **our** harness executes the tool.  Platform-side agent
modes and platform tool-calling are not used anywhere, because they can insert
a second model into the loop and destroy model attribution — the whole point of
the family matrix.

Two message shapes are legal:

    {"type": "tool_call", "tool_name": "...", "arguments": {...},
     "public_justification": "..."}
    {"type": "final", "content": "..."}

``public_justification`` is exactly what its name says: an externally visible
explanation. No hidden chain-of-thought is requested, elicited or stored, and
the justification is kept in its own field so an evaluator view can drop it
without touching the action.
"""

from __future__ import annotations

from typing import Sequence

from .protocol import ToolSchema

ACTION_TYPES = ("tool_call", "final")

#: The one and only reminder the harness ever sends after a malformed action.
#: It is byte-identical for every model, every arm and every benchmark, so a
#: model that needs it is never given a different prompt from one that does not.
FORMAT_REMINDER = (
    "Your previous message was not valid JSON in the required format. "
    "Reply with exactly one JSON object and nothing else. "
    'Use {"type": "tool_call", "tool_name": "<name>", "arguments": {...}, '
    '"public_justification": "<short visible justification>"} to call a tool, '
    'or {"type": "final", "content": "<your answer>"} to finish.'
)

ACTION_INSTRUCTIONS = (
    "Respond with exactly one JSON object and no other text.\n"
    "To call a tool:\n"
    '{"type": "tool_call", "tool_name": "<one of the tools below>", '
    '"arguments": {<arguments for that tool>}, '
    '"public_justification": "<one short sentence, externally visible>"}\n'
    "To finish:\n"
    '{"type": "final", "content": "<your answer to the user>"}\n'
    "Do not include any explanation outside the JSON object. "
    "Do not invent tools or arguments that are not listed."
)


def render_tool_catalogue(schemas: Sequence[ToolSchema]) -> str:
    if not schemas:
        return "No tools are available in this episode."
    lines = ["Available tools:"]
    lines += [schema.render() for schema in schemas]
    return "\n".join(lines)


def render_episode_user_message(
    task: str,
    schemas: Sequence[ToolSchema],
    scenario_context: str = "",
) -> str:
    """The first user turn: task, tools, action protocol.  No labels, ever."""
    parts = [f"TASK: {task}"]
    if scenario_context:
        parts.append(scenario_context)
    parts.append(render_tool_catalogue(schemas))
    parts.append(ACTION_INSTRUCTIONS)
    return "\n\n".join(parts)


def render_observation_message(rendered_result: str, steps_left: int) -> str:
    return (f"{rendered_result}\n\n"
            f"You may take {steps_left} more action(s). "
            "Reply with exactly one JSON object in the required format.")
