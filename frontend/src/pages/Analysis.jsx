import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
    BarChart3,
    BrainCircuit,
    CheckCircle2,
    Flame,
    MapPin,
    Activity,
} from "lucide-react";

import {
    getModelSummary,
    getHotspotClassification,
} from "../services/api";

function displayValue(value, digits = null) {
    if (value === null || value === undefined) {
        return "—";
    }

    if (digits !== null && Number.isFinite(Number(value))) {
        return Number(value).toFixed(digits);
    }

    return String(value);
}

function Analysis() {
    const [searchParams] = useSearchParams();
    const eventId = searchParams.get("hotspot");

    const [modelSummary, setModelSummary] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const [classification, setClassification] = useState(null);
    const [classLoading, setClassLoading] = useState(false);
    const [classError, setClassError] = useState("");

    // Load offline model benchmark results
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
                    setError(
                        err.message || "Failed to load model benchmarks"
                    );
                }
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, []);

    // Classify the selected hotspot using the production model
    useEffect(() => {
        if (!eventId) {
            setClassification(null);
            setClassError("");
            setClassLoading(false);
            return;
        }

        let cancelled = false;

        setClassLoading(true);
        setClassError("");
        setClassification(null);

        getHotspotClassification(eventId)
            .then((result) => {
                if (!cancelled) {
                    setClassification(result);
                }
            })
            .catch((err) => {
                if (!cancelled) {
                    setClassError(
                        err.message || "Failed to classify this hotspot"
                    );
                }
            })
            .finally(() => {
                if (!cancelled) setClassLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, [eventId]);

    const models = modelSummary?.model_comparison || [];
    const evidenceText = (classification?.evidence || []).join(" ");

    const observedActiveDays =
        classification?.active_days ??
        Number(evidenceText.match(/Observed active days:\s*([\d.]+)/i)?.[1]);

    const observedPersistenceDays =
        classification?.persistence_days ??
        Number(evidenceText.match(/Observed persistence days:\s*([\d.]+)/i)?.[1]);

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

            {/* SECTION 1: MODEL BENCHMARKS */}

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
                                <strong>
                                    {modelSummary.chosen_model || "XGBoost"}
                                </strong>
                                <small>{modelSummary.selection_reason}</small>
                            </div>

                            <div className="ai-result-card">
                                <span>TEST MACRO F1 / BALANCED ACC</span>
                                <strong>
                                    {displayValue(modelSummary.test_macro_f1, 4)} /{" "}
                                    {displayValue(
                                        modelSummary.test_balanced_accuracy,
                                        4
                                    )}
                                </strong>
                                <small>
                                    Evaluated on{" "}
                                    {displayValue(modelSummary.test_rows)}
                                    {" "}held-out spatial cells
                                </small>
                            </div>

                            <div className="ai-result-card">
                                <span>TRAINING DATASET &amp; FEATURES</span>
                                <strong>
                                    {displayValue(modelSummary.train_rows)} rows •{" "}
                                    {modelSummary.feature_names?.length ?? 10} features
                                </strong>
                                <small>
                                    0.10° spatial block split (no leakage)
                                </small>
                            </div>

                        </div>

                        <div className="benchmark-chart-card">

                            <div className="benchmark-chart-header">
                                <div className="evidence-result-title">
                                    <BarChart3 size={18} />
                                    MODEL SCORE COMPARISON (%)
                                </div>

                                <div className="chart-legend">
                                    <span>
                                        <i className="legend-swatch f1" />
                                        Macro F1
                                    </span>
                                    <span>
                                        <i className="legend-swatch bal" />
                                        Balanced Accuracy
                                    </span>
                                    <span>
                                        <i className="legend-swatch acc" />
                                        Overall Accuracy
                                    </span>
                                </div>
                            </div>

                            <div className="benchmark-bars">
                                {models.map((row) => {
                                    const f1Pct = (
                                        Number(row.macro_f1) * 100
                                    ).toFixed(2);

                                    const balPct = (
                                        Number(row.balanced_accuracy) * 100
                                    ).toFixed(2);

                                    const accPct = (
                                        Number(row.accuracy) * 100
                                    ).toFixed(2);

                                    return (
                                        <div
                                            key={row.name}
                                            className={`benchmark-bar-row ${
                                                row.selected ? "is-chosen" : ""
                                            }`}
                                        >
                                            <div className="benchmark-bar-label">
                                                <strong>{row.name}</strong>

                                                {row.selected && (
                                                    <span className="chosen-badge">
                                                        Chosen
                                                    </span>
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
                                            className={
                                                row.selected
                                                    ? "chosen-model-row"
                                                    : ""
                                            }
                                        >
                                            <td><strong>{row.name}</strong></td>
                                            <td>{Number(row.macro_f1).toFixed(4)}</td>
                                            <td>
                                                {Number(
                                                    row.balanced_accuracy
                                                ).toFixed(4)}
                                            </td>
                                            <td>
                                                {Number(row.accuracy).toFixed(4)}
                                            </td>
                                            <td>
                                                {Number(
                                                    row.train_seconds
                                                ).toFixed(2)}s
                                            </td>
                                            <td>
                                                <span
                                                    className={
                                                        row.selected
                                                            ? "chosen-badge"
                                                            : "bench-badge"
                                                    }
                                                >
                                                    {row.selected
                                                        ? "Chosen Model"
                                                        : "Benchmarked"}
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

            {/* SECTION 2: ACTUAL HOTSPOT CLASSIFICATION */}

            <section id="hotspot-classification" className="analysis-section">

                <div className="section-heading">
                    <div>
                        <span className="section-index">02</span>
                        <div>
                            <span className="section-label">
                                INDIVIDUAL HOTSPOT ANALYSIS
                            </span>
                            <h2>AI Thermal Source Classification</h2>
                        </div>
                    </div>
                </div>

                {!eventId ? (
                    <div className="evidence-result-box">
                        <MapPin size={22} />
                        <h3>No hotspot selected</h3>
                        <p>
                            Open Event Explorer, select a thermal hotspot
                            and click Analyze Event to see its actual
                            XGBoost classification here.
                        </p>
                    </div>
                ) : classLoading ? (
                    <div className="evidence-result-box">
                        <p>Running XGBoost classification for {eventId}...</p>
                    </div>
                ) : classError ? (
                    <div className="evidence-result-box">
                        <p>Classification failed: {classError}</p>
                    </div>
                ) : classification ? (
                    <>
                        <div className="ai-result-grid">

                            <div className="ai-result-card primary">
                                <span>PREDICTED THERMAL SOURCE</span>
                                <strong>
                                    {classification.classification_label ||
                                        classification.classification ||
                                        "Unknown"}
                                </strong>
                                <small>
                                    Hotspot ID: {classification.grid_id || eventId}
                                </small>
                            </div>

                            <div className="ai-result-card">
                                <span>PRODUCTION MODEL</span>
                                <strong>
                                    {classification.model_version || "XGBoost"}
                                </strong>
                                <small>Individual hotspot prediction</small>
                            </div>

                            <div className="ai-result-card">
                                <span>MODEL SCORE</span>
                                <strong>
                                    {displayValue(
                                        classification.model_score,
                                        4
                                    )}
                                </strong>
                                <small>
                                    Uncalibrated model score, not a probability
                                </small>
                            </div>

                        </div>

                        <div className="benchmark-chart-card">

                            <div className="evidence-result-title">
                                <Flame size={18} />
                                CLASSIFICATION DETAILS
                            </div>

                            <div className="ai-result-grid">

                                <div className="ai-result-card">
                                    <span>PREDICTED CLASS ID</span>
                                    <strong>
                                        {displayValue(
                                            classification.predicted_class
                                        )}
                                    </strong>
                                </div>

                                <div className="ai-result-card">
                                    <span>ACTIVE DAYS</span>
                                    <strong>
                                        {displayValue(
                                            observedActiveDays
                                        )}
                                    </strong>
                                </div>

                                <div className="ai-result-card">
                                    <span>PERSISTENCE DAYS</span>
                                    <strong>
                                        {displayValue(
                                            observedPersistenceDays
                                        )}
                                    </strong>
                                </div>

                            </div>

                            {classification.evidence?.length > 0 && (
                                <div className="evidence-result-box">
                                    <div className="evidence-result-title">
                                        <Activity size={18} />
                                        MODEL EVIDENCE
                                    </div>

                                    <ul>
                                        {classification.evidence.map(
                                            (item, index) => (
                                                <li key={index}>{item}</li>
                                            )
                                        )}
                                    </ul>
                                </div>
                            )}

                            {classification.explanation_summary && (
                                <div className="evidence-result-box">
                                    <strong>Explanation Summary</strong>
                                    <p>
                                        {classification.explanation_summary}
                                    </p>
                                </div>
                            )}

                            <p>
                                <small>
                                    This is an AI-generated candidate
                                    classification based on observed hotspot
                                    features. It should not be interpreted as
                                    independent confirmation of an industrial
                                    fire. Model scores are uncalibrated.
                                </small>
                            </p>

                        </div>
                    </>
                ) : null}

            </section>

        </div>
    );
}

export default Analysis;