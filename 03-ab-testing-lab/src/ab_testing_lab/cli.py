"""CLI: executa a suíte de benchmarks Monte Carlo e grava artifacts/simulation_benchmarks.json."""

from __future__ import annotations

import json
from pathlib import Path

from .simulation import run_benchmark_suite


def format_table(res: dict) -> str:
    aa, pw, pk, cp = res["aa_type1"], res["power"], res["peeking"], res["cuped"]
    rows = [
        ("A/A erro tipo I (alpha=5%)", f"{aa['type1_error']:.2%}", "~5.00%"),
        (
            f"Poder empírico (N={pw['n_per_arm']:,}/braço)",
            f"{pw['empirical_power']:.2%}",
            "~80.00%",
        ),
        (f"Peeking ingênuo (K={pk['n_looks']})", f"{pk['naive_type1']:.2%}", "> 12%"),
        (f"O'Brien-Fleming (K={pk['n_looks']})", f"{pk['obf_type1']:.2%}", "<= 5%"),
        (
            f"CUPED redução de variância (rho={cp['rho']})",
            f"{cp['empirical_reduction']:.2%}",
            "~49%",
        ),
    ]
    w = max(len(r[0]) for r in rows)
    lines = [f"{'Benchmark'.ljust(w)} | {'Empírico':>9} | Esperado", "-" * (w + 25)]
    lines += [f"{a.ljust(w)} | {b:>9} | {c}" for a, b, c in rows]
    return "\n".join(lines)


def main() -> None:
    res = run_benchmark_suite()
    out = Path("artifacts") / "simulation_benchmarks.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(format_table(res))
    print(f"\nResultados salvos em {out}")


if __name__ == "__main__":
    main()
