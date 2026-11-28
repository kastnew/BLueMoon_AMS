/**
 * Thư viện biểu đồ SVG tương tác không phụ thuộc CDN (Biểu đồ cột nhóm, Donut, Thanh ngang).
 */

import { escapeHtml } from "./utils.js";

function ensureTooltip(container) {
  let tip = container.querySelector(".chart-tooltip");
  if (!tip) {
    tip = document.createElement("div");
    tip.className = "chart-tooltip";
    tip.hidden = true;
    container.appendChild(tip);
  }
  return tip;
}

function attachHover(container, svgEl) {
  const tip = ensureTooltip(container);
  svgEl.querySelectorAll("[data-tip]").forEach((el) => {
    el.addEventListener("mouseenter", () => {
      tip.textContent = el.dataset.tip;
      tip.hidden = false;
    });
    el.addEventListener("mousemove", (e) => {
      const rect = container.getBoundingClientRect();
      tip.style.left = `${Math.min(rect.width - 170, Math.max(8, e.clientX - rect.left + 12))}px`;
      tip.style.top = `${Math.max(6, e.clientY - rect.top - 34)}px`;
    });
    el.addEventListener("mouseleave", () => {
      tip.hidden = true;
    });
  });
}

export function renderGroupedBarChart(container, { labels, series, formatValue = (v) => String(v) }) {
  if (!container) return;
  if (!labels || labels.length === 0) {
    container.innerHTML = `<div class="empty-state">Chưa có dữ liệu biểu đồ.</div>`;
    return;
  }
  const W = 580;
  const H = 250;
  const pad = { top: 18, right: 16, bottom: 34, left: 66 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  let maxVal = 0;
  series.forEach((s) => {
    s.values.forEach((v) => {
      if (v > maxVal) maxVal = v;
    });
  });
  if (maxVal <= 0) maxVal = 1;

  const gridLines = [];
  for (let i = 0; i <= 4; i++) {
    const val = (maxVal * i) / 4;
    const y = pad.top + plotH - (plotH * i) / 4;
    gridLines.push(`
      <line x1="${pad.left}" y1="${y}" x2="${W - pad.right}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="${i === 0 ? "0" : "3,3"}" />
      <text x="${pad.left - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#64748b">${escapeHtml(formatValue(val))}</text>
    `);
  }

  const groupW = plotW / labels.length;
  const barGap = 4;
  const barW = Math.max(8, Math.min(26, (groupW * 0.72 - barGap * (series.length - 1)) / series.length));
  const bars = [];
  const xLabels = [];

  labels.forEach((lbl, idx) => {
    const groupCenter = pad.left + idx * groupW + groupW / 2;
    const totalBarsW = series.length * barW + (series.length - 1) * barGap;
    const startX = groupCenter - totalBarsW / 2;

    xLabels.push(`<text x="${groupCenter}" y="${H - 10}" text-anchor="middle" font-size="11.5" fill="#475569">${escapeHtml(lbl)}</text>`);
    series.forEach((s, sIdx) => {
      const val = Number(s.values[idx] || 0);
      const h = (val / maxVal) * plotH;
      const x = startX + sIdx * (barW + barGap);
      const y = pad.top + plotH - h;
      const tipText = `${lbl} • ${s.name}: ${formatValue(val)}`;
      bars.push(
        `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="3" fill="${s.color}" data-tip="${escapeHtml(tipText)}" style="cursor:pointer;" />`
      );
    });
  });

  const legend = series
    .map((s) => `<span class="legend-item"><span class="legend-dot" style="background:${s.color};"></span>${escapeHtml(s.name)}</span>`)
    .join("");

  container.innerHTML = `
    <div class="chart-container">
      <svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Biểu đồ cột">
        ${gridLines.join("")}
        ${bars.join("")}
        ${xLabels.join("")}
      </svg>
    </div>
    <div class="chart-legend">${legend}</div>
  `;
  attachHover(container, container.querySelector("svg"));
}

export function renderDonutChart(container, { segments, centerLabel = "Tổng", centerValue = "", formatValue = (v) => String(v) }) {
  if (!container) return;
  const total = segments.reduce((acc, s) => acc + Number(s.value || 0), 0);
  if (total <= 0) {
    container.innerHTML = `<div class="empty-state">Chưa có dữ liệu phân bổ.</div>`;
    return;
  }

  const size = 210;
  const cx = size / 2;
  const cy = size / 2;
  const r = 74;
  const circ = 2 * Math.PI * r;
  let offset = 0;

  const arcs = segments.map((s) => {
    const val = Number(s.value || 0);
    const pct = (val / total) * 100;
    const len = (val / total) * circ;
    const dash = `${len.toFixed(2)} ${(circ - len).toFixed(2)}`;
    const segOffset = -offset;
    offset += len;
    const tip = `${s.label}: ${formatValue(val)} (${pct.toFixed(1)}%)`;
    return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="transparent" stroke="${s.color}" stroke-width="26"
              stroke-dasharray="${dash}" stroke-dashoffset="${segOffset.toFixed(2)}"
              transform="rotate(-90 ${cx} ${cy})" data-tip="${escapeHtml(tip)}" style="cursor:pointer;" />`;
  });

  const legend = segments
    .map((s) => {
      const pct = ((Number(s.value || 0) / total) * 100).toFixed(1);
      return `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;">
        <span class="legend-item"><span class="legend-dot" style="background:${s.color};"></span>${escapeHtml(s.label)}</span>
        <strong class="num">${escapeHtml(formatValue(s.value))} <span class="muted">(${pct}%)</span></strong>
      </div>`;
    })
    .join("");

  container.innerHTML = `
    <div class="chart-container" style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
      <svg viewBox="0 0 ${size} ${size}" width="190" height="190" style="flex-shrink:0;" role="img" aria-label="Biểu đồ tròn">
        <circle cx="${cx}" cy="${cy}" r="${r}" fill="transparent" stroke="#f1f5f9" stroke-width="26" />
        ${arcs.join("")}
        <text x="${cx}" y="${cy - 6}" text-anchor="middle" font-size="11.5" fill="#64748b">${escapeHtml(centerLabel)}</text>
        <text x="${cx}" y="${cy + 15}" text-anchor="middle" font-size="15" font-weight="700" fill="#0f172a">${escapeHtml(centerValue)}</text>
      </svg>
      <div style="flex:1;min-width:180px;display:flex;flex-direction:column;gap:8px;">
        ${legend}
      </div>
    </div>
  `;
  attachHover(container, container.querySelector("svg"));
}

export function renderHorizontalBars(container, { items, formatValue = (v) => String(v) }) {
  if (!container) return;
  if (!items || items.length === 0) {
    container.innerHTML = `<div class="empty-state">Chưa có dữ liệu.</div>`;
    return;
  }
  const maxVal = Math.max(1, ...items.map((i) => Number(i.value || 0)));
  container.innerHTML = `
    <div class="hbar-list">
      ${items
        .map((it) => {
          const val = Number(it.value || 0);
          const pct = Math.min(100, (val / maxVal) * 100);
          return `
            <div class="hbar-row">
              <div class="hbar-meta">
                <span>${escapeHtml(it.label)}</span>
                <strong class="num">${escapeHtml(formatValue(val))}</strong>
              </div>
              <div class="hbar-track">
                <div class="hbar-fill" style="width:${pct.toFixed(1)}%;background:${it.color || "#1d4ed8"};"></div>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}
