/**
 * Màn hình Tổng quan (Dashboard) theo vai trò RBAC
 */

import { apiRequest } from "../api.js";
import { renderDonutChart, renderGroupedBarChart, renderHorizontalBars } from "../charts.js";
import { escapeHtml, formatArea, formatDateTime, formatVnd, notiTypeLabel, renderBadge } from "../utils.js";

export async function renderDashboardView(container, { user, navigate }) {
  const data = await apiRequest("/api/reports/dashboard");

  if (user.role === "CU_DAN") {
    const { household, kpis, monthly_trend, recent_notifications } = data;
    container.innerHTML = `
      <div class="banner banner-info" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
        <div>
          <strong>Hộ gia đình ${escapeHtml(household?.household_code || "")}</strong> —
          Căn hộ <strong>${escapeHtml(household?.apartment_number || "")}</strong> (Tầng ${household?.floor || "—"}, Diện tích ${formatArea(household?.area)} m²)
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn btn-primary btn-sm" id="dash-pay-btn">Xem công nợ &amp; Chuyển khoản</button>
          <button type="button" class="btn btn-outline btn-sm" id="dash-ticket-btn">Gửi yêu cầu / Phản ánh</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Số thành viên đang cư trú</div>
          <div class="kpi-value">${kpis.member_count}</div>
          <div class="kpi-meta">Nhân khẩu thường trú &amp; tạm trú</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Tổng công nợ hiện tại</div>
          <div class="kpi-value ${Number(kpis.total_debt) > 0 ? "text-danger" : "text-success"}">${formatVnd(kpis.total_debt)} đ</div>
          <div class="kpi-meta">Khoản phí bắt buộc chưa hoàn tất</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Tổng đã thanh toán</div>
          <div class="kpi-value text-success">${formatVnd(kpis.total_paid)} đ</div>
          <div class="kpi-meta">Bao gồm phí định kỳ &amp; quỹ đóng góp</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Chuyển khoản chờ đối soát / Ticket</div>
          <div class="kpi-value">${kpis.pending_transfers} / ${kpis.open_tickets}</div>
          <div class="kpi-meta">Giao dịch chờ duyệt • Yêu cầu đang mở</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Biểu đồ nghĩa vụ phí 6 tháng gần nhất</h3>
              <p class="card-subtitle">So sánh số phải thu và đã thanh toán của hộ</p>
            </div>
          </div>
          <div id="resident-trend-chart"></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Thông báo &amp; Nội quy mới nhất</h3>
              <p class="card-subtitle">Cập nhật dành riêng cho hộ gia đình và toàn chung cư</p>
            </div>
            <button type="button" class="btn btn-outline btn-sm" id="dash-noti-btn">Xem tất cả</button>
          </div>
          ${
            recent_notifications.length
              ? `<div style="display:flex;flex-direction:column;gap:10px;">
                  ${recent_notifications
                    .map(
                      (n) => `
                    <div style="padding:10px 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface-alt);">
                      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
                        <strong>${escapeHtml(n.title)}</strong>
                        <span class="badge badge-info">${escapeHtml(notiTypeLabel(n.type))}</span>
                      </div>
                      <div class="muted" style="font-size:12px;margin-top:4px;">${formatDateTime(n.created_at)}</div>
                    </div>`
                    )
                    .join("")}
                </div>`
              : `<div class="empty-state">Chưa có thông báo mới.</div>`
          }
        </div>
      </div>
    `;

    document.getElementById("dash-pay-btn").onclick = () => navigate("billing");
    document.getElementById("dash-ticket-btn").onclick = () => navigate("tickets");
    document.getElementById("dash-noti-btn").onclick = () => navigate("notifications");

    renderGroupedBarChart(document.getElementById("resident-trend-chart"), {
      labels: monthly_trend.map((m) => m.month),
      series: [
        { name: "Phải thu", color: "#1d4ed8", values: monthly_trend.map((m) => Number(m.receivable)) },
        { name: "Đã nộp", color: "#059669", values: monthly_trend.map((m) => Number(m.collected)) },
        { name: "Còn nợ", color: "#dc2626", values: monthly_trend.map((m) => Number(m.remaining)) },
      ],
      formatValue: (v) => `${formatVnd(v)} đ`,
    });
    return;
  }

  // Dashboard Ban Quản trị & Thủ quỹ
  const { kpis, latest_month, charts, recent_payments } = data;
  container.innerHTML = `
    <div class="card" style="padding:14px 18px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
      <div>
        <strong>Tác vụ điều hành nhanh</strong>
        <span class="muted"> — Kỳ thu gần nhất: <strong>${escapeHtml(latest_month)}</strong></span>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn btn-primary btn-sm" id="qa-collect">Thu phí nhanh tại quầy</button>
        <button type="button" class="btn btn-outline btn-sm" id="qa-billing">Lập kỳ &amp; Chốt sổ</button>
        ${user.role === "ADMIN_BQT" ? `<button type="button" class="btn btn-outline btn-sm" id="qa-tickets">Duyệt Ticket (${kpis.pending_tickets})</button>` : ""}
        ${user.role === "ADMIN_BQT" ? `<button type="button" class="btn btn-outline btn-sm" id="qa-accounts">Duyệt Tài khoản (${kpis.pending_accounts})</button>` : ""}
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Căn hộ &amp; Hộ cư trú</div>
        <div class="kpi-value">${kpis.apartments_occupied} / ${kpis.apartments_total}</div>
        <div class="kpi-meta">${kpis.households_active} hộ hoạt động • ${kpis.residents_active} nhân khẩu</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Phải thu bắt buộc (${escapeHtml(latest_month)})</div>
        <div class="kpi-value">${formatVnd(kpis.month_receivable)} đ</div>
        <div class="kpi-meta">Tỷ lệ hoàn thành: <strong>${kpis.collection_rate_pct}%</strong></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Đã thu / Còn nợ (${escapeHtml(latest_month)})</div>
        <div class="kpi-value text-success">${formatVnd(kpis.month_collected)} đ</div>
        <div class="kpi-meta text-danger">Còn nợ: <strong>${formatVnd(kpis.month_remaining)} đ</strong></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Tổng Quỹ đóng góp tự nguyện</div>
        <div class="kpi-value" style="color:var(--primary);">${formatVnd(kpis.voluntary_total)} đ</div>
        <div class="kpi-meta">Chuyển khoản chờ đối soát: <strong>${kpis.pending_reconciliation}</strong></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Việc cần xử lý &amp; Cảnh báo</div>
        <div class="kpi-value ${kpis.security_alerts > 0 ? "text-warning" : ""}">${kpis.pending_tickets + kpis.pending_accounts + kpis.pending_reconciliation}</div>
        <div class="kpi-meta">Ticket: ${kpis.pending_tickets} • TK chờ: ${kpis.pending_accounts} • Cảnh báo: ${kpis.security_alerts}</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Biểu đồ thu phí bắt buộc 6 tháng gần nhất</h3>
            <p class="card-subtitle">Tổng hợp Phải thu, Thực thu và Dư nợ từng kỳ (VNĐ)</p>
          </div>
        </div>
        <div id="chart-monthly-trend"></div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Trạng thái hóa đơn kỳ ${escapeHtml(latest_month)}</h3>
            <p class="card-subtitle">Phân bổ số lượng hóa đơn theo tiến độ thanh toán</p>
          </div>
        </div>
        <div id="chart-invoice-status"></div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Đóng góp Quỹ tự nguyện theo đợt</h3>
            <p class="card-subtitle">Tổng thu thực tế đã xác nhận của từng quỹ</p>
          </div>
        </div>
        <div id="chart-voluntary-funds"></div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Cơ cấu nhân khẩu &amp; Tình trạng cư trú</h3>
            <p class="card-subtitle">Thống kê phục vụ quản trị dân cư &amp; báo cáo Chính quyền</p>
          </div>
        </div>
        <div id="chart-demographics"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Giao dịch thu tiền &amp; chuyển khoản gần đây</h3>
          <p class="card-subtitle">Cập nhật theo thời gian thực khi Thủ quỹ ghi nhận hoặc cư dân gửi chuyển khoản</p>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mã biên lai</th>
              <th>Hộ / Căn hộ</th>
              <th>Khoản thu</th>
              <th>Phương thức</th>
              <th class="num">Số tiền (đ)</th>
              <th>Thời điểm</th>
              <th>Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            ${
              recent_payments.length
                ? recent_payments
                    .map(
                      (p) => `
                <tr>
                  <td class="mono fw-600">${escapeHtml(p.receipt_code)}</td>
                  <td>${escapeHtml(p.household_code)} (Căn ${escapeHtml(p.apartment_number)})</td>
                  <td>${escapeHtml(p.fee_name)}</td>
                  <td>${renderBadge(p.method)}</td>
                  <td class="num fw-600">${formatVnd(p.amount)}</td>
                  <td>${formatDateTime(p.paid_at)}</td>
                  <td>${renderBadge(p.status)}</td>
                </tr>`
                    )
                    .join("")
                : `<tr><td colspan="7" class="empty-state">Chưa có giao dịch nào.</td></tr>`
            }
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.getElementById("qa-collect").onclick = () => navigate("billing");
  document.getElementById("qa-billing").onclick = () => navigate("billing");
  const qt = document.getElementById("qa-tickets");
  if (qt) qt.onclick = () => navigate("tickets");
  const qa = document.getElementById("qa-accounts");
  if (qa) qa.onclick = () => navigate("accounts");

  const trend = charts.monthly_trend || [];
  renderGroupedBarChart(document.getElementById("chart-monthly-trend"), {
    labels: trend.map((m) => m.month),
    series: [
      { name: "Phải thu", color: "#1d4ed8", values: trend.map((m) => Number(m.receivable)) },
      { name: "Đã thu", color: "#059669", values: trend.map((m) => Number(m.collected)) },
      { name: "Còn nợ", color: "#dc2626", values: trend.map((m) => Number(m.remaining)) },
    ],
    formatValue: (v) => `${formatVnd(v)} đ`,
  });

  const st = charts.invoice_status || { PAID: 0, PARTIAL: 0, UNPAID: 0 };
  const totalInv = (st.PAID || 0) + (st.PARTIAL || 0) + (st.UNPAID || 0);
  renderDonutChart(document.getElementById("chart-invoice-status"), {
    centerLabel: "Hóa đơn",
    centerValue: `${totalInv}`,
    segments: [
      { label: "Đã đóng đủ", value: st.PAID || 0, color: "#059669" },
      { label: "Đóng một phần", value: st.PARTIAL || 0, color: "#d97706" },
      { label: "Chưa đóng", value: st.UNPAID || 0, color: "#dc2626" },
    ],
    formatValue: (v) => `${v} HĐ`,
  });

  const volFunds = charts.voluntary_by_fund || [];
  const fundColors = ["#0284c7", "#059669", "#7c3aed", "#d97706"];
  renderHorizontalBars(document.getElementById("chart-voluntary-funds"), {
    items: volFunds.map((f, idx) => ({
      label: f.name,
      value: Number(f.amount),
      color: fundColors[idx % fundColors.length],
    })),
    formatValue: (v) => `${formatVnd(v)} đ`,
  });

  const demo = charts.demographics || {};
  renderHorizontalBars(document.getElementById("chart-demographics"), {
    items: [
      { label: "Thường trú", value: demo.THUONG_TRU || 0, color: "#059669" },
      { label: "Tạm trú", value: demo.TAM_TRU || 0, color: "#0ea5e9" },
      { label: "Tạm vắng", value: demo.TAM_VANG || 0, color: "#d97706" },
      { label: "Trẻ em (< 18 tuổi)", value: demo.CHILDREN_U18 || 0, color: "#6366f1" },
      { label: "Độ tuổi lao động (18–59)", value: demo.ADULT_18_59 || 0, color: "#1d4ed8" },
      { label: "Người cao tuổi (≥ 60)", value: demo.SENIOR_60P || 0, color: "#0f766e" },
    ],
    formatValue: (v) => `${v} người`,
  });
}
