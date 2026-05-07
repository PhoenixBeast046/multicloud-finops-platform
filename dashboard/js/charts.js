/**
 * Chart.js visualizations for the FinOps Dashboard.
 * Renders after data-loader.js fires the "dataReady" event.
 */

const CHART_DEFAULTS = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      labels: {
        color: "#8b949e",
        font: { size: 12 },
        boxWidth: 12,
        padding: 16
      }
    },
    tooltip: {
      backgroundColor: "#1c2128",
      borderColor: "#30363d",
      borderWidth: 1,
      titleColor: "#e6edf3",
      bodyColor: "#8b949e",
      callbacks: {
        label: ctx => ` $${ctx.parsed.y?.toFixed(2) ?? ctx.parsed?.toFixed(2)}`
      }
    }
  },
  scales: {
    x: {
      grid:  { color: "rgba(48,54,61,0.5)" },
      ticks: { color: "#8b949e", font: { size: 11 } }
    },
    y: {
      grid:  { color: "rgba(48,54,61,0.5)" },
      ticks: {
        color: "#8b949e",
        font: { size: 11 },
        callback: v => `$${v}`
      }
    }
  }
};

let charts = {};

document.addEventListener("dataReady", () => {
  renderCloudComparisonChart();
  renderTeamBreakdownChart();
  renderSpotRatioChart();
  renderWeeklyTrendChart();
});

function renderCloudComparisonChart() {
  const ctx = document.getElementById("cloud-comparison");
  if (!ctx) return;

  const data = window.dashboardData.summary;
  if (!data) return;

  destroyChart("cloudComparison");

  charts.cloudComparison = new Chart(ctx, {
    type: "bar",
    data: {
      labels: ["AWS", "GCP"],
      datasets: [{
        label: "Weekly Spend",
        data: [data.aws_weekly_total, data.gcp_weekly_total],
        backgroundColor: ["rgba(255,153,0,0.75)", "rgba(66,133,244,0.75)"],
        borderColor:     ["#ff9900",              "#4285f4"],
        borderWidth: 1,
        borderRadius: 4
      }]
    },
    options: {
      ...CHART_DEFAULTS,
      plugins: {
        ...CHART_DEFAULTS.plugins,
        legend: { display: false },
        tooltip: {
          ...CHART_DEFAULTS.plugins.tooltip,
          callbacks: {
            label: ctx => ` $${ctx.parsed.y.toFixed(2)}`
          }
        }
      }
    }
  });
}

function renderTeamBreakdownChart() {
  const ctx = document.getElementById("team-breakdown");
  if (!ctx) return;

  const byTeam = window.dashboardData.summary?.by_team;
  if (!byTeam || !Object.keys(byTeam).length) return;

  destroyChart("teamBreakdown");

  const teams  = Object.keys(byTeam);
  const values = Object.values(byTeam);

  const COLORS = [
    "#58a6ff", "#3fb950", "#d29922", "#a371f7",
    "#f85149", "#79c0ff", "#56d364", "#e3b341"
  ];

  charts.teamBreakdown = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: teams.map(t => t.charAt(0).toUpperCase() + t.slice(1)),
      datasets: [{
        data: values,
        backgroundColor: COLORS.slice(0, teams.length).map(c => c + "cc"),
        borderColor:     COLORS.slice(0, teams.length),
        borderWidth: 1,
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "65%",
      plugins: {
        legend: {
          position: "right",
          labels: {
            color: "#8b949e",
            font: { size: 12 },
            boxWidth: 12,
            padding: 10
          }
        },
        tooltip: {
          backgroundColor: "#1c2128",
          borderColor: "#30363d",
          borderWidth: 1,
          titleColor: "#e6edf3",
          bodyColor: "#8b949e",
          callbacks: {
            label: ctx => ` $${ctx.parsed.toFixed(2)} (${ctx.dataset.data[ctx.dataIndex] / values.reduce((a, b) => a + b, 0) * 100 | 0}%)`
          }
        }
      }
    }
  });
}

function renderSpotRatioChart() {
  const ctx = document.getElementById("spot-ratio");
  if (!ctx) return;

  const spotData = window.dashboardData.summary?.spot_ratio;
  if (!spotData) return;

  destroyChart("spotRatio");

  charts.spotRatio = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: ["Spot", "On-Demand"],
      datasets: [{
        data: [spotData.spot_pct || 0, spotData.on_demand_pct || 100],
        backgroundColor: ["rgba(63,185,80,0.75)", "rgba(248,81,73,0.75)"],
        borderColor:     ["#3fb950",              "#f85149"],
        borderWidth: 1,
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "65%",
      plugins: {
        legend: {
          position: "right",
          labels: {
            color: "#8b949e",
            font: { size: 12 },
            boxWidth: 12,
            padding: 10
          }
        },
        tooltip: {
          backgroundColor: "#1c2128",
          borderColor: "#30363d",
          borderWidth: 1,
          titleColor: "#e6edf3",
          bodyColor: "#8b949e",
          callbacks: {
            label: ctx => ` ${ctx.parsed.toFixed(1)}%`
          }
        }
      }
    }
  });
}

function renderWeeklyTrendChart() {
  const ctx = document.getElementById("weekly-trend");
  if (!ctx) return;

  const services = window.dashboardData.summary?.top_services;
  if (!services?.length) return;

  destroyChart("weeklyTrend");

  // Show top 5 services as horizontal bar
  const labels = services.map(s => s.service);
  const values = services.map(s => s.weekly_cost);

  charts.weeklyTrend = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "Weekly Cost",
        data: values,
        backgroundColor: "rgba(88,166,255,0.65)",
        borderColor:     "#58a6ff",
        borderWidth: 1,
        borderRadius: 4
      }]
    },
    options: {
      ...CHART_DEFAULTS,
      indexAxis: "y",
      plugins: {
        ...CHART_DEFAULTS.plugins,
        legend: { display: false }
      },
      scales: {
        x: {
          ...CHART_DEFAULTS.scales.x,
          ticks: {
            ...CHART_DEFAULTS.scales.x.ticks,
            callback: v => `$${v}`
          }
        },
        y: {
          grid:  { display: false },
          ticks: { color: "#8b949e", font: { size: 11 } }
        }
      }
    }
  });
}

function destroyChart(name) {
  if (charts[name]) {
    charts[name].destroy();
    charts[name] = null;
  }
}
