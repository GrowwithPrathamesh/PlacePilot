// Chart.js Reusable Wrappers (safe destroy + responsive sizing)
const _instances = new Map();

function destroyExisting(canvasId) {
  const existing = _instances.get(canvasId);
  if (existing) {
    existing.destroy();
    _instances.delete(canvasId);
  }
}

function getCanvas(canvasId) {
  const el = document.getElementById(canvasId);
  if (!el || !window.Chart) return null;
  destroyExisting(canvasId);
  return el;
}

export function renderDoughnutChart(canvasId, { labels, values, colors }) {
  const canvas = getCanvas(canvasId);
  if (!canvas) return null;
  const chart = new window.Chart(canvas, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{ data: values, backgroundColor: colors, borderWidth: 2, borderColor: "#ffffff" }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "66%",
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 12, padding: 14, font: { family: "DM Sans" } } },
      },
    },
  });
  _instances.set(canvasId, chart);
  return chart;
}

export function renderBarChart(canvasId, { labels, datasets, horizontal = false, maxVal = undefined }) {
  const canvas = getCanvas(canvasId);
  if (!canvas) return null;
  const chart = new window.Chart(canvas, {
    type: "bar",
    data: { labels, datasets },
    options: {
      indexAxis: horizontal ? "y" : "x",
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: {
          beginAtZero: true,
          max: horizontal ? maxVal : undefined,
          grid: { color: "#e2e8f0" },
        },
        y: {
          beginAtZero: true,
          max: !horizontal ? maxVal : undefined,
          grid: { color: "#e2e8f0" },
        },
      },
      plugins: {
        legend: { display: datasets.length > 1, position: "bottom" },
      },
    },
  });
  _instances.set(canvasId, chart);
  return chart;
}

export function renderLineChart(canvasId, { labels, label, values, color = "#1e40af" }) {
  const canvas = getCanvas(canvasId);
  if (!canvas) return null;
  const chart = new window.Chart(canvas, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label,
          data: values,
          borderColor: color,
          backgroundColor: "rgba(30, 64, 175, 0.08)",
          fill: true,
          tension: 0.3,
          pointRadius: 4,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { beginAtZero: true, max: 100, grid: { color: "#e2e8f0" } },
        x: { grid: { display: false } },
      },
      plugins: { legend: { display: false } },
    },
  });
  _instances.set(canvasId, chart);
  return chart;
}
