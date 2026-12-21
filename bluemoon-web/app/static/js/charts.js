/**
 * Thư viện biểu đồ SVG tương tác không phụ thuộc CDN (Biểu đồ cột nhóm, Donut, Thanh ngang).
 */

import { escapeHtml } from "./utils.js";

function toSafeNumber(v) {
  const num = Number(v);
  return Number.isFinite(num) && num > 0 ? num : 0;
}

function ensureTooltip(host) {
  let tip = host.querySelector(".chart-tooltip");
  if (!tip) {
    tip = document.createElement("div");
    tip.className = "chart-tooltip";
    tip.hidden = true;
    host.appendChild(tip);
  }
  return tip;
}

function attachHover(container, svgEl) {
  if (!container || !svgEl) return;
  const host = svgEl.closest(".chart-container") || container;
  const tip = ensureTooltip(host);
  svgEl.querySelectorAll("[data-tip]").forEach((el) => {
    el.addEventListener("mouseenter", () => {
      tip.textContent = el.dataset.tip;
      tip.hidden = false;
    });
    el.addEventListener("mousemove", (e) => {
      const rect = host.getBoundingClientRect();
      const maxLeft = Math.max(8, rect.width - 180);
      tip.style.left = `${Math.max(8, Math.min(maxLeft, e.clientX - rect.left + 12))}px`;
      tip.style.top = `${Math.max(6, e.clientY - rect.top - 34)}px`;
    });
    el.addEventListener("mouseleave", () => {
      tip.hidden = true;
    });
  });
}

export function renderGroupedBarChart(
  container,
  {
    labels = [],
    series = [],
    formatValue = (v) => String(v),
    formatAxisValue = null,
    emptyMessage = "Chưa có dữ liệu biểu đồ.",
  } = {}
) {
  if (!container) return;
  const safeLabels = Array.isArray(labels) ? labels : [];
  const safeSeries = Array.isArray(series)
    ? series.map((s) => ({
        name: s?.name || "",
        color: s?.color || "#1d4ed8",
        values: Array.isArray(s?.values) ? s.values.map(toSafeNumber) : [],
      }))
    : [];

  if (safeLabels.length === 0 || safeSeries.length === 0) {
    container.innerHTML = `<div class="empty-state" data-chart-empty="true">${escapeHtml(emptyMessage)}</div>`;
    return;
  }

  let maxVal = 0;
  safeSeries.forEach((s) => {
    for (let i = 0; i < safeLabels.length; i++) {
      const v = toSafeNumber(s.values[i]);
      if (v > maxVal) maxVal = v;
    }
  });

  if (maxVal <= 0) {
    container.innerHTML = `<div class="empty-state" data-chart-empty="true" data-chart-zero="true">${escapeHtml(emptyMessage)}</div>`;
    return;
  }

  const axisFormatter = typeof formatAxisValue === "function" ? formatAxisValue : formatValue;
  const W = 600;
  const H = 256;
  const pad = { top: 18, right: 16, bottom: 36, left: 88 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const gridLines = [];
  for (let i = 0; i <= 4; i++) {
    const val = (maxVal * i) / 4;
    const y = pad.top + plotH - (plotH * i) / 4;
    gridLines.push(`
      <line x1="${pad.left}" y1="${y.toFixed(1)}" x2="${W - pad.right}" y2="${y.toFixed(1)}" stroke="#e2e8f0" stroke-dasharray="${i === 0 ? "0" : "3,3"}" />
      <text x="${pad.left - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#64748b">${escapeHtml(axisFormatter(val))}</text>
    `);
  }

  const groupW = plotW / safeLabels.length;
  const barGap = 4;
  const barW = Math.max(8, Math.min(26, (groupW * 0.72 - barGap * (safeSeries.length - 1)) / safeSeries.length));
  const bars = [];
  const xLabels = [];

  safeLabels.forEach((lbl, idx) => {
    const groupCenter = pad.left + idx * groupW + groupW / 2;
    const totalBarsW = safeSeries.length * barW + (safeSeries.length - 1) * barGap;
    const startX = groupCenter - totalBarsW / 2;

    xLabels.push(
      `<text x="${groupCenter.toFixed(1)}" y="${H - 12}" text-anchor="middle" font-size="11" fill="#475569">${escapeHtml(lbl)}</text>`
    );
    safeSeries.forEach((s, sIdx) => {
      const val = toSafeNumber(s.values[idx]);
      const h = (val / maxVal) * plotH;
      const barH = val > 0 ? Math.max(2, h) : 0;
      const x = startX + sIdx * (barW + barGap);
      const y = pad.top + plotH - barH;
      const tipText = `${lbl} • ${s.name}: ${formatValue(val)}`;
      if (barH > 0) {
        bars.push(
          `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" rx="3" fill="${s.color}" data-tip="${escapeHtml(tipText)}" style="cursor:pointer;" />`
        );
      }
    });
  });

  const legend = safeSeries
    .map((s) => `<span class="legend-item"><span class="legend-dot" style="background:${s.color};"></span>${escapeHtml(s.name)}</span>`)
    .join("");

  container.innerHTML = `
    <div class="chart-container">
      <svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block;max-width:100%;height:auto;" role="img" aria-label="Biểu đồ cột">
        ${gridLines.join("")}
        ${bars.join("")}
        ${xLabels.join("")}
      </svg>
    </div>
    <div class="chart-legend">${legend}</div>
  `;
  attachHover(container, container.querySelector("svg"));
}

export function renderDonutChart(
  container,
  {
    segments = [],
    centerLabel = "Tổng",
    centerValue = "0",
    formatValue = (v) => String(v),
    emptyMessage = "Chưa có dữ liệu phân bổ.",
  } = {}
) {
  if (!container) return;
  const safeSegments = Array.isArray(segments)
    ? segments.map((s) => ({
        label: s?.label || "",
        value: toSafeNumber(s?.value),
        color: s?.color || "#1d4ed8",
      }))
    : [];
  const total = safeSegments.reduce((acc, s) => acc + s.value, 0);
  if (safeSegments.length === 0 || total <= 0) {
    container.innerHTML = `<div class="empty-state" data-chart-empty="true">${escapeHtml(emptyMessage)}</div>`;
    return;
  }

  const size = 210;
  const cx = size / 2;
  const cy = size / 2;
  const r = 74;
  const circ = 2 * Math.PI * r;
  let offset = 0;

  const arcs = safeSegments
    .filter((s) => s.value > 0)
    .map((s) => {
      const pct = (s.value / total) * 100;
      const len = (s.value / total) * circ;
      const dash = `${len.toFixed(2)} ${Math.max(0, circ - len).toFixed(2)}`;
      const segOffset = -offset;
      offset += len;
      const tip = `${s.label}: ${formatValue(s.value)} (${pct.toFixed(1)}%)`;
      return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="transparent" stroke="${s.color}" stroke-width="26"
                stroke-dasharray="${dash}" stroke-dashoffset="${segOffset.toFixed(2)}"
                transform="rotate(-90 ${cx} ${cy})" data-tip="${escapeHtml(tip)}" style="cursor:pointer;" />`;
    });

  const legend = safeSegments
    .map((s) => {
      const pct = ((s.value / total) * 100).toFixed(1);
      return `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;flex-wrap:wrap;">
        <span class="legend-item"><span class="legend-dot" style="background:${s.color};"></span>${escapeHtml(s.label)}</span>
        <strong class="num">${escapeHtml(formatValue(s.value))} <span class="muted">(${pct}%)</span></strong>
      </div>`;
    })
    .join("");

  container.innerHTML = `
    <div class="chart-container" style="display:flex;align-items:center;justify-content:center;gap:18px;flex-wrap:wrap;">
      <svg viewBox="0 0 ${size} ${size}" width="184" height="184" style="flex-shrink:0;max-width:100%;height:auto;" role="img" aria-label="Biểu đồ tròn">
        <circle cx="${cx}" cy="${cy}" r="${r}" fill="transparent" stroke="#f1f5f9" stroke-width="26" />
        ${arcs.join("")}
        <text x="${cx}" y="${cy - 6}" text-anchor="middle" font-size="11.5" fill="#64748b">${escapeHtml(centerLabel)}</text>
        <text x="${cx}" y="${cy + 15}" text-anchor="middle" font-size="15" font-weight="700" fill="#0f172a">${escapeHtml(centerValue)}</text>
      </svg>
      <div style="flex:1;min-width:160px;max-width:100%;display:flex;flex-direction:column;gap:8px;">
        ${legend}
      </div>
    </div>
  `;
  attachHover(container, container.querySelector("svg"));
}

export function renderHorizontalBars(
  container,
  { items = [], formatValue = (v) => String(v), emptyMessage = "Chưa có dữ liệu." } = {}
) {
  if (!container) return;
  const safeItems = Array.isArray(items)
    ? items.map((it) => ({
        label: it?.label || "",
        value: toSafeNumber(it?.value),
        color: it?.color || "#1d4ed8",
      }))
    : [];
  if (safeItems.length === 0) {
    container.innerHTML = `<div class="empty-state" data-chart-empty="true">${escapeHtml(emptyMessage)}</div>`;
    return;
  }

  const maxVal = Math.max(0, ...safeItems.map((i) => i.value));
  container.innerHTML = `
    ${
      maxVal <= 0
        ? `<div class="muted" data-chart-zero="true" style="font-size:12.5px;margin-bottom:8px;">${escapeHtml(emptyMessage)}</div>`
        : ""
    }
    <div class="hbar-list">
      ${safeItems
        .map((it) => {
          const pct = maxVal > 0 ? Math.min(100, (it.value / maxVal) * 100) : 0;
          return `
            <div class="hbar-row">
              <div class="hbar-meta" style="gap:8px;flex-wrap:wrap;">
                <span style="min-width:0;overflow-wrap:anywhere;">${escapeHtml(it.label)}</span>
                <strong class="num">${escapeHtml(formatValue(it.value))}</strong>
              </div>
              <div class="hbar-track">
                <div class="hbar-fill" style="width:${pct.toFixed(1)}%;background:${it.color};"></div>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}
