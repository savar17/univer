"""Master evaluation runner: executes all 3 controlled experiments, builds web bundle, and plots charts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "evaluation"))

from eval_change_detection import run_change_detection_evaluation
from eval_failures import run_failure_evaluation
from eval_scenarios import run_scenario_evaluation
from univer_guide.pipeline import export_web_bundle


def plot_comparison_chart(cd_summary: dict, out_path: Path) -> None:
    """Bar chart comparing Baseline A (Raw HTML) vs Proposed Detector B with 95% Wilson error bars."""
    base = cd_summary["baseline_raw_html"]
    prop = cd_summary["proposed_default_t3_entity_guard"]

    metrics_labels = ["Precision", "Recall", "Accuracy", "False-Alert Rate"]
    base_vals = [
        base["precision"]["rate"],
        base["recall"]["rate"],
        base["accuracy"]["rate"],
        base["false_alert_rate"]["rate"],
    ]
    base_err_low = [
        base["precision"]["rate"] - base["precision"]["ci_low"],
        base["recall"]["rate"] - base["recall"]["ci_low"],
        base["accuracy"]["rate"] - base["accuracy"]["ci_low"],
        base["false_alert_rate"]["rate"] - base["false_alert_rate"]["ci_low"],
    ]
    base_err_high = [
        base["precision"]["ci_high"] - base["precision"]["rate"],
        base["recall"]["ci_high"] - base["recall"]["rate"],
        base["accuracy"]["ci_high"] - base["accuracy"]["rate"],
        base["false_alert_rate"]["ci_high"] - base["false_alert_rate"]["rate"],
    ]

    prop_vals = [
        prop["precision"]["rate"],
        prop["recall"]["rate"],
        prop["accuracy"]["rate"],
        prop["false_alert_rate"]["rate"],
    ]
    prop_err_low = [
        prop["precision"]["rate"] - prop["precision"]["ci_low"],
        prop["recall"]["rate"] - prop["recall"]["ci_low"],
        prop["accuracy"]["rate"] - prop["accuracy"]["ci_low"],
        prop["false_alert_rate"]["rate"] - prop["false_alert_rate"]["ci_low"],
    ]
    prop_err_high = [
        prop["precision"]["ci_high"] - prop["precision"]["rate"],
        prop["recall"]["ci_high"] - prop["recall"]["rate"],
        prop["accuracy"]["ci_high"] - prop["accuracy"]["rate"],
        prop["false_alert_rate"]["ci_high"] - prop["false_alert_rate"]["rate"],
    ]

    x = list(range(len(metrics_labels)))
    width = 0.36

    fig, ax = plt.subplots(figsize=(8.4, 4.6), dpi=300)
    ax.bar(
        [i - width / 2 for i in x],
        base_vals,
        width=width,
        yerr=[base_err_low, base_err_high],
        capsize=4,
        label="Baseline A: Raw HTML SHA-256",
        color="#9aa8ba",
        edgecolor="#4a5568",
    )
    ax.bar(
        [i + width / 2 for i in x],
        prop_vals,
        width=width,
        yerr=[prop_err_low, prop_err_high],
        capsize=4,
        label="Proposed Detector B (Normalized + Entity Guard, t=3)",
        color="#14498a",
        edgecolor="#0c2f5a",
    )

    ax.set_ylabel("Proportion (0.0 to 1.0)")
    ax.set_title("Change-Detection Performance on Controlled Test Corpus (N = 60, 95% Wilson CI)", pad=28)
    ax.set_xticks(x)
    ax.set_xticklabels(metrics_labels)
    ax.set_ylim(0, 1.14)
    ax.grid(axis="y", linestyle="--", alpha=0.45)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.12), ncol=2, frameon=True, fontsize=8.8)

    for idx, val in enumerate(base_vals):
        ax.text(idx - width / 2, min(1.08, val + base_err_high[idx] + 0.025), f"{val:.2f}", ha="center", fontsize=8.5)
    for idx, val in enumerate(prop_vals):
        ax.text(idx + width / 2, min(1.08, val + prop_err_high[idx] + 0.025), f"{val:.2f}", ha="center", fontsize=8.5, fontweight="bold")

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def plot_sensitivity_chart(cd_summary: dict, out_path: Path) -> None:
    """Plot sensitivity sweep over min_changed_tokens with and without factual-entity guard."""
    rows = cd_summary["sensitivity_sweep"]
    with_guard = [r for r in rows if r["use_entity_guard"]]
    no_guard = [r for r in rows if not r["use_entity_guard"]]

    xs = [r["min_changed_tokens"] for r in with_guard]

    fig, ax = plt.subplots(figsize=(8.4, 4.6), dpi=300)
    ax.plot(xs, [r["f1"] for r in with_guard], marker="o", linewidth=2.2, color="#14498a", label="F1 (With Entity Guard)")
    ax.plot(xs, [r["recall"] for r in with_guard], marker="s", linestyle="--", color="#1d7a46", label="Recall (With Entity Guard)")
    ax.plot(xs, [r["f1"] for r in no_guard], marker="^", linewidth=2.0, color="#c27803", label="F1 (No Entity Guard)")
    ax.plot(xs, [r["false_alert_rate"] for r in with_guard], marker="x", linestyle=":", linewidth=2.0, color="#b91c1c", label="False-Alert Rate (With Entity Guard)")

    ax.axvline(3, color="#52627a", linestyle="-.", linewidth=1.2, alpha=0.8)
    ax.text(3.35, 0.22, "Selected switch-point (t = 3)", fontsize=8.8, color="#334155")

    ax.set_xlabel("Minimum Changed Tokens Threshold (t)")
    ax.set_ylabel("Metric Value (0.0 to 1.0)")
    ax.set_title("Threshold Sensitivity Sweep and Effect of Factual-Entity Guard (N = 60)", pad=32)
    ax.set_xticks(xs)
    ax.set_ylim(-0.05, 1.08)
    ax.grid(True, linestyle="--", alpha=0.45)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.15), ncol=2, frameon=True, fontsize=8.5)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def main() -> None:
    results_dir = ROOT / "results"
    data_dir = ROOT / "data"

    # 1. Build static web bundle
    export_web_bundle(data_dir, ROOT / "web" / "data" / "published_guide.json")

    # 2. Run all 3 controlled evaluations
    scen = run_scenario_evaluation(data_dir, results_dir)
    cd = run_change_detection_evaluation(results_dir)
    fail = run_failure_evaluation(results_dir)

    # 3. Generate figures
    plot_comparison_chart(cd, results_dir / "fig_change_detection_comparison.png")
    plot_sensitivity_chart(cd, results_dir / "fig_threshold_sensitivity.png")

    # 4. Save consolidated summary
    consolidated = {
        "scenarios": {
            "n_scenarios": scen["n_scenarios"],
            "n_passed": scen["n_passed"],
            "routing_accuracy": scen["routing_accuracy"],
            "source_reference_completeness": scen["source_reference_completeness"],
        },
        "change_detection": {
            "n_pairs": cd["n_pairs"],
            "baseline_raw_html": cd["baseline_raw_html"],
            "proposed_default_t3_entity_guard": cd["proposed_default_t3_entity_guard"],
        },
        "failure_handling": {
            "n_trials_total": fail["n_trials_total"],
            "n_fault_trials": fail["n_fault_trials"],
            "fault_detection_and_categorization_rate": fail["fault_detection_and_categorization_rate"],
            "last_good_snapshot_retention_rate": fail["last_good_snapshot_retention_rate"],
            "latency_ms": fail["latency_ms"],
        },
    }
    with (results_dir / "summary_metrics.json").open("w", encoding="utf-8") as fh:
        json.dump(consolidated, fh, ensure_ascii=False, indent=2)

    print(json.dumps(consolidated, indent=2))


if __name__ == "__main__":
    main()
