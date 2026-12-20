import { fetchTeacherRiskOverview, predictOuladRisk } from "./api.js";
import { lazyChart } from "./ui.js";
function populateOuladInputs(features) {
  document.getElementById("feat-clicks").value = features.total_vle_clicks_60d ?? 0;
  document.getElementById("feat-days").value = features.active_vle_days_60d ?? 0;
  document.getElementById("feat-avg-clicks").value = features.avg_daily_clicks_60d ?? 0;
  document.getElementById("feat-since-last").value =
    features.days_since_last_activity_60d !== null && features.days_since_last_activity_60d !== undefined
      ? features.days_since_last_activity_60d
      : "";
  document.getElementById("feat-submitted").value = features.assessments_submitted_60d ?? 0;
  document.getElementById("feat-avg-score").value =
    features.avg_assessment_score_60d !== null && features.avg_assessment_score_60d !== undefined
      ? features.avg_assessment_score_60d
      : "";
  document.getElementById("feat-missed").value = features.assessments_missed_due_60d ?? 0;
}

function readOuladInputs() {
  const sinceVal = document.getElementById("feat-since-last").value.trim();
  const scoreVal = document.getElementById("feat-avg-score").value.trim();
  return {
    total_vle_clicks_60d: Number(document.getElementById("feat-clicks").value || 0),
    active_vle_days_60d: Number(document.getElementById("feat-days").value || 0),
    avg_daily_clicks_60d: Number(document.getElementById("feat-avg-clicks").value || 0),
    days_since_last_activity_60d: sinceVal === "" ? null : Number(sinceVal),
    assessments_submitted_60d: Number(document.getElementById("feat-submitted").value || 0),
    avg_assessment_score_60d: scoreVal === "" ? null : Number(scoreVal),
    assessments_missed_due_60d: Number(document.getElementById("feat-missed").value || 0),
  };
}

function renderModelComparisonChart(lrMetrics, rfMetrics) {
  const canvas = document.getElementById("model-comparison-chart");
  if (!canvas || !window.Chart) return;

  const labels = ["Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC"];
  const lrVals = [
    lrMetrics.accuracy,
    lrMetrics.precision,
    lrMetrics.recall,
    lrMetrics.f1_score,
    lrMetrics.roc_auc,
  ];
  const rfVals = [
    rfMetrics.accuracy,
    rfMetrics.precision,
    rfMetrics.recall,
    rfMetrics.f1_score,
    rfMetrics.roc_auc,
  ];

  new window.Chart(canvas, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Logistic Regression",
          data: lrVals,
          backgroundColor: "#a1aabc",
        },
        {
          label: "Random Forest",
          data: rfVals,
          backgroundColor: "#214fe3",
        },
      ],
    },
    options: {
      animation: false,
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { min: 0, max: 1 },
      },
    },
  });
}

export async function support() {
  const data = await fetchTeacherRiskOverview();

  // 1. Live Student Learning Support Table
  const supportBody = document.getElementById("live-support-body");
  supportBody.textContent = "";
  if (!data.live_support || data.live_support.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.textContent = "No students enrolled in your courses yet.";
    row.appendChild(cell);
    supportBody.appendChild(row);
  } else {
    data.live_support.forEach((stu) => {
      const tr = document.createElement("tr");

      const cName = document.createElement("td");
      cName.textContent = `${stu.student_name} (${stu.student_email})`;

      const cAtt = document.createElement("td");
      cAtt.textContent = String(stu.total_attempts);

      const cAcc = document.createElement("td");
      cAcc.textContent = stu.accuracy_percentage !== null ? `${stu.accuracy_percentage}%` : "—";

      const cMast = document.createElement("td");
      cMast.textContent =
        stu.average_mastery !== null ? `${Math.round(stu.average_mastery * 100)}%` : "—";

      const cStatus = document.createElement("td");
      const badge = document.createElement("span");
      if (stu.support_status === "Needs Support") badge.className = "badge badge-error";
      else if (stu.support_status === "Developing") badge.className = "badge badge-warning";
      else if (stu.support_status === "On Track") badge.className = "badge badge-success";
      else badge.className = "badge badge-info";
      badge.textContent = stu.support_status;
      cStatus.appendChild(badge);

      const cInd = document.createElement("td");
      const indText = (stu.indicators || []).join(" ");
      const remText =
        stu.recommended_remedial_topics && stu.recommended_remedial_topics.length > 0
          ? ` | Remedial: ${stu.recommended_remedial_topics.join(", ")}`
          : "";
      cInd.textContent = `${indText}${remText}`;

      tr.append(cName, cAtt, cAcc, cMast, cStatus, cInd);
      supportBody.appendChild(tr);
    });
  }

  // 2. OULAD Model Status & Examples
  const modelBadge = document.getElementById("oulad-model-badge");
  modelBadge.textContent = data.model_available ? "Ready" : "Unavailable";
  modelBadge.className = data.model_available ? "badge badge-success" : "badge badge-error";

  const selectEl = document.getElementById("oulad-example-select");
  selectEl.textContent = "";
  const examples = data.oulad_demo_examples || [];
  if (examples.length === 0) {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = "No OULAD held-out examples available";
    selectEl.appendChild(opt);
  } else {
    examples.forEach((ex, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      opt.textContent = `${ex.label} — ${ex.module_presentation} (Actual: ${ex.actual_final_result})`;
      selectEl.appendChild(opt);
    });

    let currentOriginalOutcome = "";
    const modNote = document.getElementById("oulad-input-modified-note");

    const applyExample = (idx) => {
      const ex = examples[idx];
      if (!ex) return;
      populateOuladInputs(ex.features);
      currentOriginalOutcome = `${ex.actual_final_result} (At-Risk=${ex.actual_at_risk_label})`;
      document.getElementById("pred-actual-outcome").textContent = currentOriginalOutcome;
      if (modNote) {
        modNote.textContent = "";
        modNote.classList.add("hidden");
      }
    };

    document.querySelectorAll(".oulad-feat-input").forEach((inp) => {
      inp.addEventListener("input", () => {
        document.getElementById("pred-actual-outcome").textContent = "Custom inputs";
        if (modNote) {
          modNote.textContent = `Inputs modified — the original observed dataset outcome (${currentOriginalOutcome}) belongs only to the unmodified record and is not a validated outcome for these modified inputs.`;
          modNote.classList.remove("hidden");
        }
      });
    });

    applyExample(0);
    selectEl.addEventListener("change", () => {
      applyExample(Number(selectEl.value));
    });
  }

  const runPredict = async () => {
    const btn = document.getElementById("run-oulad-predict-btn");
    btn.disabled = true;
    btn.textContent = "Predicting...";
    try {
      const result = await predictOuladRisk(readOuladInputs());
      document.getElementById("pred-risk-score").textContent =
        `${Math.round(result.risk_probability * 1000) / 10}%`;
      const catEl = document.getElementById("pred-risk-category");
      catEl.textContent = result.risk_category;
      document.getElementById("oulad-pred-disclaimer").textContent =
        `${result.model_name}: ${result.disclaimer}`;
    } catch (err) {
      document.getElementById("oulad-pred-disclaimer").textContent = `Error: ${err.message}`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Predict risk";
    }
  };

  document.getElementById("run-oulad-predict-btn").addEventListener("click", runPredict);
  if (data.model_available && examples.length > 0) {
    await runPredict();
  }

  // 3. OULAD Evaluation Metrics Table, Confusion Matrix, & Chart
  const evalData = data.oulad_evaluation;
  const compBody = document.getElementById("model-comparison-body");
  compBody.textContent = "";

  if (!evalData) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.textContent = "OULAD evaluation metrics not generated yet.";
    row.appendChild(cell);
    compBody.appendChild(row);
    return;
  }

  const ds = evalData.dataset_summary;
  document.getElementById("eval-meta-badge").textContent = `Selected: ${evalData.selected_model}`;
  document.getElementById("eval-dataset-summary").textContent =
    `OULAD Day-${evalData.prediction_cutoff_days} cohort: ${ds.final_usable_rows} usable rows (${ds.unique_students} unique students) after excluding ${ds.excluded_withdrew_by_cutoff} early withdrawals. Train=${evalData.train_samples} | Held-out Test=${evalData.test_samples}.`;

  const lr = evalData.test_metrics.logistic_regression;
  const rf = evalData.test_metrics.random_forest;

  [
    ["Logistic Regression", lr],
    ["Random Forest", rf],
  ].forEach(([name, m]) => {
    const tr = document.createElement("tr");
    const labelCell = document.createElement("td");
    labelCell.textContent = name === evalData.selected_model ? `${name} (Selected)` : name;
    labelCell.style.fontWeight = name === evalData.selected_model ? "700" : "500";

    const cells = [
      labelCell,
      ...[m.accuracy, m.precision, m.recall, m.f1_score, m.roc_auc].map((val) => {
        const td = document.createElement("td");
        td.textContent = String(val);
        return td;
      }),
    ];
    tr.append(...cells);
    compBody.appendChild(tr);
  });

  lazyChart(document.getElementById("model-comparison-chart"), () => renderModelComparisonChart(lr, rf));

  const selectedMetrics = evalData.selected_model === "Random Forest" ? rf : lr;
  const cm = selectedMetrics.confusion_matrix;
  const cmWrap = document.getElementById("confusion-matrix-table-wrap");
  cmWrap.textContent = "";
  const cmTable = document.createElement("table");
  const cmHead = document.createElement("thead");
  const hRow = document.createElement("tr");
  ["Actual \\ Predicted", "Not At-Risk (0)", "At-Risk (1)"].forEach((txt) => {
    const th = document.createElement("th");
    th.textContent = txt;
    hRow.appendChild(th);
  });
  cmHead.appendChild(hRow);

  const cmBody = document.createElement("tbody");
  [
    ["Not At-Risk (0)", `${cm[0][0]} (TN)`, `${cm[0][1]} (FP)`],
    ["At-Risk (1)", `${cm[1][0]} (FN)`, `${cm[1][1]} (TP)`],
  ].forEach((vals) => {
    const tr = document.createElement("tr");
    vals.forEach((v, idx) => {
      const td = document.createElement("td");
      td.textContent = v;
      if (idx === 0) td.style.fontWeight = "600";
      tr.appendChild(td);
    });
    cmBody.appendChild(tr);
  });
  cmTable.append(cmHead, cmBody);
  cmWrap.appendChild(cmTable);

  // 4. Offline BKT ASSISTments Evaluation (Saved JSON)
  const bktEl = document.getElementById("bkt-eval-summary");
  if (bktEl) {
    const bkt = data.bkt_evaluation;
    if (!bkt) {
      bktEl.textContent = "Offline BKT dataset evaluation report not found.";
    } else {
      bktEl.textContent =
        `Dataset: ${bkt.dataset} | Interactions evaluated: ${bkt.total_interactions_evaluated.toLocaleString()} ` +
        `(${bkt.unique_students} students, ${bkt.unique_skills} skills) | ` +
        `ROC-AUC: ${bkt.roc_auc} | Brier score: ${bkt.brier_score}.`;
    }
  }
}
