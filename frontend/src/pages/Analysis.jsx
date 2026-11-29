import { useEffect, useState } from "react";
import { BarChart3, BrainCircuit, CheckCircle2 } from "lucide-react";

import { getModelSummary } from "../services/api";

function displayValue(value, digits = null) {
    if (value === null || value === undefined) {
        return "\u2014";
    }
    if (digits !== null && Number.isFinite(Number(value))) {
        return Number(value).toFixed(digits);
    }
    return String(value);
}

function Analysis() {
    const [modelSummary, setModelSummary] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;
        setLoading(true);

        getModelSummary()
            .then((result) => {
                if (!cancelled) {
                    setModelSummary(result);
                    setError("");
                }
            })
            .catch((err) => {
                if (!cancelled) {
                    setModelSummary(null);
                    setError(err.message || "Failed to load model benchmarks");
                }
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, []);

    const models = modelSummary?.model_comparison || [];

    return (
        <div className="analysis-page">
            <section className="analysis-header">
                <div className="analysis-eyebrow">
                    <BrainCircuit size={14} />
                    AI ANALYSIS / MODEL BENCHMARKS
                </div>

                <h1>Model Evaluation &amp; Selection</h1>

                <p>
                    Comparison of five supervised classifiers trained on the same
                    10 NASA FIRMS thermal/temporal features using a 0.10° spatial
                    block split to prevent geographic leakage.
                </p>
            </section>

            <section id="model-benchmark" className="analysis-section">
                <div className="section-heading">
                    <div>
                        <span className="section-index">01</span>
                        <div>
                            <span className="section-label">
                                MODEL BENCHMARK SUMMARY
                            </span>
                            <h2>Trained Models &amp; Performance Graph</h2>
                        </div>
                    </div>

                    {modelSummary?.chosen_model && (
                        <div className="result-available">
                            <CheckCircle2 size={16} />
                            CHOSEN: {modelSummary.chosen_model.toUpperCase()}
                        </div>
                    )}
                </div>

                {loading ? (
                    <div className="evidence-result-box">
                        <p>Loading model benchmark metrics...</p>
                    </div>
                ) : error ? (
                    <div className="evidence-result-box">
                        <p>{error}</p>
                    </div>
                ) : modelSummary ? (
                    <>
                        <div className="ai-result-grid">
                            <div className="ai-result-card primary">
                                <span>CHOSEN PRODUCTION MODEL</span>
                                <strong>{modelSummary.chosen_model || "XGBoost"}</strong>
                                <small>{modelSummary.selection_reason}</small>
                            </div>

                            <div className="ai-result-card">
                                <span>TEST MACRO F1 / BALANCED ACC</span>
                                <strong>
                                    {displayValue(modelSummary.test_macro_f1, 4)} /{" "}
                                    {displayValue(modelSummary.test_balanced_accuracy, 4)}
                                </strong>
                                <small>
                                    Evaluated on {displayValue(modelSummary.test_rows)} held-out spatial cells
                                </small>
                            </div>

                            <div className="ai-result-card">
                                <span>TRAINING DATASET &amp; FEATURES</span>
                                <strong>
                                    {displayValue(modelSummary.train_rows)} rows •{" "}
                                    {modelSummary.feature_names?.length ?? 10} features
                                </strong>
                                <small>0.10° spatial block split (no leakage)</small>
                            </div>
                        </div>

                        <div className="benchmark-chart-card">
                            <div className="benchmark-chart-header">
                                <div className="evidence-result-title">
                                    <BarChart3 size={18} />
                                    MODEL SCORE COMPARISON (%)
                                </div>

                                <div className="chart-legend">
                                    <span><i className="legend-swatch f1" /> Macro F1</span>
                                    <span><i className="legend-swatch bal" /> Balanced Accuracy</span>
                                    <span><i className="legend-swatch acc" /> Overall Accuracy</span>
                                </div>
                            </div>

                            <div className="benchmark-bars">
                                {models.map((row) => {
                                    const f1Pct = (Number(row.macro_f1) * 100).toFixed(2);
                                    const balPct = (Number(row.balanced_accuracy) * 100).toFixed(2);
                                    const accPct = (Number(row.accuracy) * 100).toFixed(2);

                                    return (
                                        <div
                                            key={row.name}
                                            className={`benchmark-bar-row ${row.selected ? "is-chosen" : ""}`}
                                        >
                                            <div className="benchmark-bar-label">
                                                <strong>{row.name}</strong>
                                                {row.selected && (
                                                    <span className="chosen-badge">Chosen</span>
                                                )}
                                            </div>

                                            <div className="benchmark-bar-tracks">
                                                <div className="track-line">
                                                    <div
                                                        className="track-fill f1"
                                                        style={{ width: `${f1Pct}%` }}
                                                    />
                                                    <span>{f1Pct}%</span>
                                                </div>
                                                <div className="track-line">
                                                    <div
                                                        className="track-fill bal"
                                                        style={{ width: `${balPct}%` }}
                                                    />
                                                    <span>{balPct}%</span>
                                                </div>
                                                <div className="track-line">
                                                    <div
                                                        className="track-fill acc"
                                                        style={{ width: `${accPct}%` }}
                                                    />
                                                    <span>{accPct}%</span>
                                                </div>
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                        </div>

                        <div className="model-comparison-wrap">
                            <table className="model-comparison-table">
                                <thead>
                                    <tr>
                                        <th>Model</th>
                                        <th>Macro F1</th>
                                        <th>Balanced Accuracy</th>
                                        <th>Accuracy</th>
                                        <th>Train Time</th>
                                        <th>Status</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {models.map((row) => (
                                        <tr
                                            key={row.name}
                                            className={row.selected ? "chosen-model-row" : ""}
                                        >
                                            <td><strong>{row.name}</strong></td>
                                            <td>{Number(row.macro_f1).toFixed(4)}</td>
                                            <td>{Number(row.balanced_accuracy).toFixed(4)}</td>
                                            <td>{Number(row.accuracy).toFixed(4)}</td>
                                            <td>{Number(row.train_seconds).toFixed(2)}s</td>
                                            <td>
                                                <span className={row.selected ? "chosen-badge" : "bench-badge"}>
                                                    {row.selected ? "Chosen Model" : "Benchmarked"}
                                                </span>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </>
                ) : null}
            </section>
        </div>
    );
}

export default Analysis;
