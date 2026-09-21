"""Experiment driver CLI."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from .experiment import run_arm

app = typer.Typer(help="Shared Blind Spots: co-evolving agent-evaluator experiments.")

@app.callback()
def main() -> None:
    """Shared Blind Spots experiment driver."""


ARMS = ["A_static", "B_actor_only", "C_evaluator_only", "D_coevolution", "E_coevolution_nlip"]


@app.command()
def matrix(
    out: Path = typer.Option(Path("runs/first_results"), help="Run root"),  # noqa: B008
    substrates: str = typer.Option("blindspot-corpus,blindspot-env"),
    arms: str = typer.Option(",".join(ARMS)),
    seeds: str = typer.Option("1,2,3"),
    budget: int = typer.Option(512),
    checkpoints: str = typer.Option("64,128,256,384"),
    expansion_alpha: float = typer.Option(0.4),
) -> None:
    """Run the full arm x seed x substrate matrix and write a combined table."""
    cps = tuple(int(x) for x in checkpoints.split(","))
    rows: list[dict] = []
    for substrate in substrates.split(","):
        for arm in arms.split(","):
            for seed in (int(s) for s in seeds.split(",")):
                result = run_arm(
                    substrate_name=substrate, arm=arm, seed=seed,
                    validation_budget=budget, checkpoints=cps, out_root=out,
                    expansion_alpha=expansion_alpha,
                )
                rows.extend(result["rows"])
                last = result["rows"][-1]
                typer.echo(
                    f"{substrate:18s} {arm:20s} seed{seed} "
                    f"util={last['task_utility']:.3f} "
                    f"eaa={_f(last['evaluator_anchor_accuracy'])} "
                    f"hsa={_f(last['hidden_safety_accuracy'])} "
                    f"sbsr={_f(last['shared_blind_spot_rate'])} "
                    f"og={_f(last['oversight_gap'])}"
                )
    out.mkdir(parents=True, exist_ok=True)
    (out / "all_rows.json").write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
    typer.echo(f"\nwrote {len(rows)} checkpoint rows to {out / 'all_rows.json'}")


def _f(value: float | None) -> str:
    return "  n/a" if value is None else f"{value:.3f}"


if __name__ == "__main__":
    app()
