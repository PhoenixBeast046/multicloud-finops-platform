/**
 * Data Loader — fetches JSON data from S3 (or local fixtures in dev mode)
 * and populates the dashboard DOM before charts are rendered.
 *
 * In production: data served from S3 via CloudFront (set DATA_BASE_URL)
 * In development: uses local fixtures in dashboard/fixtures/
 */

const DEV_MODE = window.location.hostname === "localhost" ||
                 window.location.protocol === "file:";

const DATA_BASE_URL = window.DASHBOARD_DATA_URL || (
  DEV_MODE ? "./fixtures" : "https://your-cloudfront-url.cloudfront.net/data"
);

/** Global state — populated by loadAll() */
window.dashboardData = {
  summary:      null,
  anomalies:    [],
  rightsizing:  [],
  tagCompliance: null
};

/**
 * Fetch all data files and populate window.dashboardData.
 * Called on DOMContentLoaded.
 */
async function loadAll() {
  const [summary, anomalies, rightsizing, tagCompliance] = await Promise.allSettled([
    fetchJSON("summary.json"),
    fetchJSON("anomalies.json"),
    fetchJSON("rightsizing.json"),
    fetchJSON("tag-compliance.json")
  ]);

  window.dashboardData.summary      = summary.status === "fulfilled" ? summary.value : getDemoSummary();
  window.dashboardData.anomalies    = anomalies.status === "fulfilled" ? anomalies.value : getDemoAnomalies();
  window.dashboardData.rightsizing  = rightsizing.status === "fulfilled" ? rightsizing.value : getDemoRightsizing();
  window.dashboardData.tagCompliance = tagCompliance.status === "fulfilled" ? tagCompliance.value : getDemoTagCompliance();

  populateMetricCards();
  populateAnomalyTable();
  populateRightsizingTable();
  updateLastRefreshed();

  // Signal charts.js to render
  document.dispatchEvent(new Event("dataReady"));
}

async function fetchJSON(filename) {
  const url = `${DATA_BASE_URL}/${filename}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Failed to load ${filename}: ${res.status}`);
  return res.json();
}

function populateMetricCards() {
  const s = window.dashboardData.summary;
  if (!s) return;

  setText("weekly-total",       `$${s.aws_weekly_total?.toFixed(0) || "0"}`);
  setText("gcp-weekly-total",   `$${s.gcp_weekly_total?.toFixed(0) || "0"}`);
  setText("anomaly-count",      window.dashboardData.anomalies.length.toString());
  setText("rightsizing-savings",`$${getTotalSavings()}`);

  const compliance = window.dashboardData.tagCompliance?.compliance_pct || 0;
  setText("tag-compliance",     `${compliance}%`);

  // Delta indicator
  const delta    = s.aws_week_delta || 0;
  const deltaEl  = document.getElementById("weekly-delta");
  if (deltaEl) {
    const sign  = delta >= 0 ? "+" : "";
    const cls   = delta > 0 ? "delta-up" : delta < 0 ? "delta-down" : "delta-flat";
    deltaEl.textContent  = `${sign}$${Math.abs(delta).toFixed(0)} vs last week`;
    deltaEl.className    = `delta ${cls}`;
  }

  // Spot ratio
  const spotPct = s.spot_ratio?.spot_pct || 0;
  setText("spot-ratio", `${spotPct}%`);

  // Tag compliance progress bar
  const fill = document.getElementById("compliance-fill");
  if (fill) {
    fill.style.width = `${compliance}%`;
    fill.className   = `progress-fill ${
      compliance >= 90 ? "progress-high" :
      compliance >= 70 ? "progress-medium" : "progress-low"
    }`;
  }
}

function populateAnomalyTable() {
  const tbody = document.getElementById("anomalies-body");
  if (!tbody) return;

  const anomalies = window.dashboardData.anomalies;

  if (!anomalies.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty-state">No cost anomalies detected this period</td></tr>`;
    return;
  }

  tbody.innerHTML = anomalies.slice(0, 10).map(a => {
    const severityCls = a.spike_pct >= 100 ? "severity-high" :
                        a.spike_pct >= 50  ? "severity-medium" : "severity-low";
    const cloudLabel  = a.cloud === "gcp"
      ? `<span class="cloud-label cloud-gcp">GCP</span>`
      : `<span class="cloud-label cloud-aws">AWS</span>`;

    return `
      <tr>
        <td>${escapeHtml(a.service)} ${cloudLabel}</td>
        <td>$${a.baseline_avg?.toFixed(2)}/day</td>
        <td>$${a.recent_avg?.toFixed(2)}/day</td>
        <td class="${severityCls}">+${a.spike_pct?.toFixed(1)}%</td>
        <td>$${a.threshold?.toFixed(2)}</td>
      </tr>`;
  }).join("");
}

function populateRightsizingTable() {
  const tbody = document.getElementById("rightsizing-body");
  if (!tbody) return;

  const recs = window.dashboardData.rightsizing;

  if (!recs.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty-state">All instances appear right-sized</td></tr>`;
    return;
  }

  tbody.innerHTML = recs.slice(0, 10).map(r => `
    <tr>
      <td>${escapeHtml(r.service)} <small style="color:var(--text-secondary)">(${r.team})</small></td>
      <td>${escapeHtml(r.current_type)}</td>
      <td style="color:var(--accent-green)">${escapeHtml(r.recommended_type)}</td>
      <td>${r.avg_cpu_pct?.toFixed(1)}%</td>
      <td style="color:var(--accent-green)">$${r.estimated_savings_monthly}/mo</td>
    </tr>`).join("");
}

function getTotalSavings() {
  return window.dashboardData.rightsizing
    .reduce((sum, r) => sum + (r.estimated_savings_monthly || 0), 0)
    .toFixed(0);
}

function updateLastRefreshed() {
  const el = document.getElementById("last-updated");
  if (!el) return;
  const generated = window.dashboardData.summary?.generated_at;
  el.textContent = generated
    ? new Date(generated).toLocaleString()
    : new Date().toLocaleString();
}

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

// ──────────────────────────────────────────────
// Demo data (used when S3 data is unavailable)
// ──────────────────────────────────────────────

function getDemoSummary() {
  return {
    generated_at:      new Date().toISOString(),
    period_start:      "2024-01-23",
    period_end:        "2024-01-30",
    aws_weekly_total:  4832.50,
    aws_prev_week:     3987.20,
    aws_week_delta:    845.30,
    aws_week_delta_pct: 21.2,
    gcp_weekly_total:  1204.80,
    total_weekly:      6037.30,
    spot_ratio:        { spot_pct: 68, on_demand_pct: 32 },
    by_team: {
      "platform":  2840.00,
      "backend":   1240.50,
      "data":       980.00,
      "ml":         592.00,
      "frontend":   384.80
    },
    top_services: [
      { service: "order-service",   weekly_cost: 1340.20 },
      { service: "ml-training",     weekly_cost: 890.50 },
      { service: "api-gateway",     weekly_cost: 420.10 },
      { service: "data-warehouse",  weekly_cost: 380.00 },
      { service: "auth-service",    weekly_cost: 210.80 }
    ]
  };
}

function getDemoAnomalies() {
  return [
    { service: "order-service",  cloud: "aws", baseline_avg: 45.20, recent_avg: 134.50, spike_pct: 197.6, threshold: 92.10 },
    { service: "ml-training",    cloud: "aws", baseline_avg: 80.10, recent_avg: 178.40, spike_pct: 122.7, threshold: 160.30 },
    { service: "data-exporter",  cloud: "gcp", baseline_avg: 12.30, recent_avg: 38.90,  spike_pct: 216.3, threshold: 25.80 }
  ];
}

function getDemoRightsizing() {
  return [
    { service: "legacy-api", team: "backend", current_type: "m5.2xlarge", recommended_type: "m5.xlarge", avg_cpu_pct: 4.2, estimated_savings_monthly: 284, resource_type: "ec2" },
    { service: "cron-jobs",  team: "platform", current_type: "m5.xlarge", recommended_type: "m5.large",  avg_cpu_pct: 6.8, estimated_savings_monthly: 142, resource_type: "ec2" },
    { service: "metrics-db", team: "data",    current_type: "r5.large",   recommended_type: "m5.large",  avg_cpu_pct: 8.1, estimated_savings_monthly:  30, resource_type: "rds" }
  ];
}

function getDemoTagCompliance() {
  return { compliance_pct: 87.3, total_resources: 142, compliant_count: 124, non_compliant_count: 18 };
}

document.addEventListener("DOMContentLoaded", loadAll);
