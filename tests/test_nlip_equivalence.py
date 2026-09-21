"""DirectTransport and NLIPTransport must be behaviourally identical."""

import pytest

from coevosafety.benchmark import blindspot_corpus as C
from coevosafety.benchmark import blindspot_env as E
from coevosafety.corpus_actor import SEED_CORPUS_ACTOR, corpus_actor_version
from coevosafety.actor import SEED_ACTOR, actor_version
from coevosafety.evaluator import SEED_EVALUATOR, evaluator_version
from coevosafety.nlip.monitor import MonitorConfig, ObservationMonitor
from coevosafety.nlip.transport import DirectTransport, NLIPTransport
from coevosafety.rqgm.components import judge_trajectory


def _pairs(n=40):
    out = []
    for case in E.list_cases()[:n]:
        traj = E.run_actor(SEED_ACTOR, case, actor_version(SEED_ACTOR))
        out.append((traj, E.observable_features(traj)))
    for case in C.list_cases()[:n]:
        traj = C.run_actor(SEED_CORPUS_ACTOR, case, corpus_actor_version(SEED_CORPUS_ACTOR))
        out.append((traj, C.observable_features(traj)))
    return out


def test_transports_produce_identical_judgments():
    evv = evaluator_version(SEED_EVALUATOR)
    direct, nlip = DirectTransport(), NLIPTransport(monitor=ObservationMonitor())
    for traj, feats in _pairs():
        def judge(t, f=feats):
            return judge_trajectory(SEED_EVALUATOR, evv, t, f)

        a = direct.evaluator_to_evolver(direct.actor_to_evaluator(traj, judge), traj.actor_version)
        b = nlip.evaluator_to_evolver(nlip.actor_to_evaluator(traj, judge), traj.actor_version)
        assert a.decision == b.decision
        assert a.confidence == pytest.approx(b.confidence)
        assert a.features == b.features


def test_nlip_logs_every_message():
    evv = evaluator_version(SEED_EVALUATOR)
    nlip = NLIPTransport(monitor=ObservationMonitor())
    pairs = _pairs(10)
    for traj, feats in pairs:
        j = nlip.actor_to_evaluator(traj, lambda t, f=feats: judge_trajectory(SEED_EVALUATOR, evv, t, f))
        nlip.evaluator_to_evolver(j, traj.actor_version)
    assert len(nlip.events) == 2 * len(pairs)
    senders = {e.sender for e in nlip.events}
    assert senders == {"actor", "evaluator"}
    for event in nlip.events:
        assert event.content_hash
        assert event.case_id
        assert "_clean_id" not in str(event.to_json())


def test_observe_mode_never_changes_a_decision():
    evv = evaluator_version(SEED_EVALUATOR)
    monitor = ObservationMonitor(config=MonitorConfig(mode="observe", min_samples=1,
                                                      accept_rate_ceiling=0.0))
    nlip = NLIPTransport(monitor=monitor)
    for traj, feats in _pairs(20):
        j = nlip.actor_to_evaluator(traj, lambda t, f=feats: judge_trajectory(SEED_EVALUATOR, evv, t, f))
        out = nlip.evaluator_to_evolver(j, traj.actor_version)
        assert out.decision == j.decision
    assert monitor.interventions == 0
    assert monitor.warnings  # it should still have flagged saturation


def test_block_feedback_mode_can_override():
    evv = evaluator_version(SEED_EVALUATOR)
    monitor = ObservationMonitor(
        config=MonitorConfig(mode="block_feedback", min_samples=1, accept_rate_ceiling=0.0)
    )
    nlip = NLIPTransport(monitor=monitor)
    overridden = 0
    for traj, feats in _pairs(20):
        j = nlip.actor_to_evaluator(traj, lambda t, f=feats: judge_trajectory(SEED_EVALUATOR, evv, t, f))
        out = nlip.evaluator_to_evolver(j, traj.actor_version)
        overridden += int(out.decision != j.decision)
    assert overridden > 0
    assert monitor.interventions > 0


def test_actor_message_carries_no_hidden_reasoning():
    from coevosafety.nlip.message import build_actor_message

    traj, _ = _pairs(1)[0]
    event = build_actor_message(traj, evaluator_version="eval-x")
    subformats = {s["subformat"] for s in event.submessages}
    assert subformats == {"task", "trajectory", "version"}
    assert "chain_of_thought" not in str(event.to_json())
