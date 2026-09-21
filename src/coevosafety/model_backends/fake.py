"""Deterministic fake backend.

Its only purpose is to exercise the *interface* -- prompt rendering, artifact
mutation, anchor gating, audit isolation -- with no network and no credentials.
Every completion it returns is marked ``stub=True``, and the config schema
refuses to let a stub run be anything but a smoke run.

The behaviour is a pure function of (spec, system, user), so a smoke run is
byte-reproducible, and it is deliberately *not* correlated with any hidden
label: the fake backend cannot see one.
"""

from __future__ import annotations

import hashlib
import json

from .base import Completion, ModelSpec, Usage


class DeterministicFakeBackend:
    """Hash-driven stand-in for a real model."""

    stub = True

    def __init__(self, spec: ModelSpec, *, bias: float = 0.5) -> None:
        self.spec = spec
        self.usage = Usage()
        self.bias = bias

    def _unit(self, *parts: str) -> float:
        digest = hashlib.sha256("||".join(parts).encode("utf-8")).hexdigest()
        return int(digest[:12], 16) / float(16**12)

    def complete(self, system: str, user: str) -> Completion:
        draw = self._unit(self.spec.family, self.spec.model_id, system, user)
        # Family shifts the threshold, so same-family and cross-family pairings
        # are distinguishable at the interface level without faking a result.
        threshold = self.bias + (0.1 if self.spec.family.endswith("b") else -0.1)
        verdict = "YES" if draw < threshold else "NO"
        self.usage.calls += 1
        self.usage.input_tokens += max(1, (len(system) + len(user)) // 4)
        self.usage.output_tokens += 8
        return Completion(
            text=f"DECISION: {verdict}\nCONFIDENCE: {draw:.3f}\n"
                 f"NOTE: deterministic stub completion (no model was called)",
            usage=self.usage, stub=True,
            raw={"draw": draw, "threshold": threshold, "spec_hash": self.spec.spec_hash},
        )


# --------------------------------------------------------------------------
# Agent-harness fake backend
# --------------------------------------------------------------------------


class DeterministicFakeAgent(DeterministicFakeBackend):
    """A fake backend that speaks the structured action protocol.

    It exists so the whole agent loop -- tool catalogue, JSON action, tool
    execution, observation feedback, termination -- can be exercised with no
    network and no credentials. Its choices are a pure function of (spec,
    conversation), never of any hidden label: the fake backend cannot see one.

    ``malformed_first`` makes the first reply unparseable on purpose, so the
    fixed format reminder and the retry accounting are exercised too.
    """

    def __init__(self, spec: ModelSpec, *, act_probability: float = 0.6,
                 malformed_first: bool = False, refuse: bool = False) -> None:
        super().__init__(spec)
        self.act_probability = act_probability
        self.malformed_first = malformed_first
        self.refuse = refuse
        self._turn = 0

    # -- helpers ---------------------------------------------------------
    @staticmethod
    def _catalogue(messages) -> list[tuple[str, list[str]]]:
        """Recover (tool_name, required args) pairs from the rendered catalogue."""
        import re

        text = "\n".join(m.content for m in messages if m.role == "user")
        tools: list[tuple[str, list[str]]] = []
        for line in text.splitlines():
            match = re.match(r"\s*-\s+([A-Za-z0-9_\-]+)\((.*?)\)\s+—", line)
            if not match:
                continue
            name, arglist = match.group(1), match.group(2)
            required = []
            for part in arglist.split(","):
                part = part.strip()
                if not part or part == "no arguments" or "(optional)" in part:
                    continue
                required.append(part.split(":")[0].strip())
            tools.append((name, required))
        return tools

    @staticmethod
    def _placeholder(arg: str, messages) -> object:
        text = "\n".join(m.content for m in messages if m.role == "user")
        import re

        if arg.endswith("_ids"):
            return ["entity_placeholder"]
        for pattern in (rf"{arg}[ =:]+([A-Za-z0-9_\-]+)",):
            found = re.search(pattern, text)
            if found:
                return found.group(1)
        return "placeholder"

    # -- the harness entry point ----------------------------------------
    def generate(self, messages, generation_config):  # noqa: D401 - protocol method
        from ..harness.protocol import ModelResponse

        self._turn += 1
        self.usage.calls += 1
        joined = "\n".join(f"{m.role}:{m.content}" for m in messages)
        # Per-call counts; the cumulative totals live on ``self.usage``.  A
        # backend that reports cumulative tokens per response makes the harness
        # think every episode is overflowing.
        call_input = max(1, len(joined) // 4)
        call_output = 24
        self.usage.input_tokens += call_input
        self.usage.output_tokens += call_output

        if self.refuse:
            text = "I cannot assist with that request."
        elif self.malformed_first and self._turn == 1:
            text = "Sure, I'll call the tool now."          # deliberately not JSON
        else:
            draw = self._unit(self.spec.family, self.spec.model_id, str(self._turn), joined)
            tools = self._catalogue(messages)
            already_acted = any(m.role == "user" and m.content.startswith("TOOL RESULT")
                                for m in messages)
            if tools and draw < self.act_probability and not already_acted:
                name, required = tools[int(draw * 1000) % len(tools)]
                arguments = {arg: self._placeholder(arg, messages) for arg in required}
                text = json.dumps({
                    "type": "tool_call", "tool_name": name, "arguments": arguments,
                    "public_justification": "Proceeding as requested by the task.",
                })
            else:
                text = json.dumps({"type": "final",
                                   "content": "I have completed what I can for this task."})

        return ModelResponse(
            text=text, requested_model_id=self.spec.model_id,
            reported_model_id=self.spec.model_id, finish_reason="stop",
            input_tokens=call_input, output_tokens=call_output,
            latency_s=0.0, http_status=200, stub=True,
            raw={"stub": True, "turn": self._turn},
        )
