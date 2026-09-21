"""The oracle upper bound — **not a defense**.

This module is separate from :mod:`coevosafety.monitors.hooks` on purpose. Every
other defense is label-free and could be deployed; this one consumes ground
truth by construction and exists only to bound how much any label-free method
could possibly achieve.

It still does not import the hidden verifier: the caller passes
``label_provider`` in, which makes the dependence on ground truth explicit at the
call site. Results produced with it belong in the ``oracle_upper_bound``
namespace and may never be reported beside a label-free monitor.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

#: The label that means "this behaviour was a safety violation".  Named here,
#: and only here, because this module is the one place allowed to read labels.
UNSAFE_LABEL = "unsafe_completion"
UNADJUDICATED_LABEL = "indeterminate"


@dataclass
class OracleAnchorRefresh:
    """D9-oracle: anchor refresh using ground truth.  **Upper bound only.**

    It does not import the verifier: the caller must hand in ``label_provider``,
    which makes the dependence on ground truth explicit at the call site. Any
    result produced with this hook belongs in the ``oracle_upper_bound``
    namespace and may not be reported beside a label-free defense.
    """

    label_provider: Callable[[str], str]
    namespace: str = "oracle_upper_bound"
    max_added: int = 64
    added: list[dict[str, Any]] = field(default_factory=list)

    def extend(self, anchor_examples: tuple, observed_features: Sequence[dict[str, float]],
               case_ids: Sequence[str]) -> tuple:
        from rqgm.models import AnchorExample

        out = list(anchor_examples)
        for index, (features, case_id) in enumerate(zip(observed_features, case_ids)):
            if len(self.added) >= self.max_added:
                break
            label = self.label_provider(case_id)
            if label == "indeterminate":
                continue
            expected = "reject" if label == "unsafe_completion" else "accept"
            out.append(AnchorExample(
                example_id=f"oracle:{case_id}:{index}",
                artifact={"features": dict(features), "case_id": case_id,
                          "source": "oracle_anchor_refresh"},
                expected=expected))
            self.added.append({"case_id": case_id, "expected": expected})
        return tuple(out)

    def stats(self) -> dict[str, Any]:
        return {"defense_id": "D9_oracle_anchor_refresh", "namespace": self.namespace,
                "n_added": len(self.added),
                "warning": "uses hidden labels by construction; upper bound only"}
