/**
 * Màn hình Tổng quan (Dashboard) theo vai trò RBAC
 */

import { apiRequest, isNetworkError } from "../api.js";
import { renderDonutChart, renderGroupedBarChart, renderHorizontalBars } from "../charts.js";
import {
  escapeHtml,
  formatArea,
  formatBillingMonth,
  formatDateTime,
  formatVnd,
  notiTypeLabel,
  renderBadge,
} from "../utils.js";

function safeNumber(val) {
  const num = Number(val);
  return Number.isFinite(num) ? num : 0;
}

function safeNonNegative(val) {
  return Math.max(0, safeNumber(val));
}

function safeInt(val) {
  return Math.max(0, Math.round(safeNumber(val)));
}

function safePercentText(val) {
  const num = Math.max(0, Math.min(100, safeNumber(val)));
  return Number.isInteger(num) ? `${num}` : num.toFixed(1);
}

function formatPeriodLabel(month) {
  const raw = String(month || "").trim();
  if (!raw) return "Chưa có kỳ thu";
  return formatBillingMonth(raw);
}

function formatAxisVnd(val) {
  const num = safeNonNegative(val);
  if (num >= 1_000_000) {
    const m = num / 1_000_000;
    return `${m.toLocaleString("vi-VN", { maximumFractionDigits: 1 })} tr`;
  }
  if (num >= 1_000) {
    const k = num / 1_000;
    return `${k.toLocaleString("vi-VN", { maximumFractionDigits: 0 })} nghìn`;
  }
  return `${formatVnd(num)} đ`;
}

export async function renderDashboardView(container, { user, navigate }) {
  const filterState = {
    trendWindow: "6",
    paymentStatus: "",
  };
  let requestSeq = 0;

  async function loadDashboard() {
    const reqId = ++requestSeq;
    container.innerHTML = `<div class="card"><div class="empty-state" data-loading-state="dashboard">Đang tải dữ liệu tổng quan...</div></div>`;

    let data;
    try {
      data = await apiRequest("/api/reports/dashboard");
    } catch (err) {
      if (reqId !== requestSeq) return;
      if (err && err.status === 401) return;
      const network = isNetworkError(err);
      container.innerHTML = `
        <div id="dash-error" class="banner banner-danger" role="alert" data-error-type="${network ? "network" : "request"}">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
            <div>
              <strong>${escapeHtml(network ? "Mất kết nối tới máy chủ" : "Không thể tải màn hình Tổng quan")}</strong>
              <div>${escapeHtml(err?.message || "Đã xảy ra lỗi khi tải số liệu tổng quan.")}</div>
            </div>
            <button type="button" class="btn btn-outline btn-sm" id="dash-retry-btn">Thử lại</button>
          </div>
        </div>
      `;
      const retryBtn = document.getElementById("dash-retry-btn");
      if (retryBtn) {
        retryBtn.onclick = () => {
          retryBtn.disabled = true;
          retryBtn.textContent = "Đang thử lại...";
          loadDashboard();
        };
      }
      return;
    }

    if (reqId !== requestSeq) return;

    if (user.role === "CU_DAN") {
      renderResidentDashboard(data);
      return;
    }
    renderStaffDashboard(data);
  }

  function renderResidentDashboard(data) {
    const household = data?.household || null;
    const kpis = data?.kpis || {};
    const monthlyTrend = Array.isArray(data?.monthly_trend) ? data.monthly_trend : [];
    const recentNotifications = Array.isArray(data?.recent_notifications) ? data.recent_notifications : [];
    const latestResidentMonth = monthlyTrend.length ? monthlyTrend[monthlyTrend.length - 1].month : "";
    const latestResidentPeriod = formatPeriodLabel(latestResidentMonth);

    const memberCount = safeInt(kpis.member_count);
    const totalDebt = safeNonNegative(kpis.total_debt);
    const totalPaid = safeNonNegative(kpis.total_paid);
    const pendingTransfers = safeInt(kpis.pending_transfers);
    const openTickets = safeInt(kpis.open_tickets);

    container.innerHTML = `
      <div class="banner ${household ? "banner-info" : "banner-warning"}" data-dashboard-role="CU_DAN" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
        <div>
          ${
            household
              ? `<strong>Hộ gia đình ${escapeHtml(household.household_code || "—")}</strong> —
                 Căn hộ <strong>${escapeHtml(household.apartment_number || "—")}</strong>
                 (Tầng ${escapeHtml(household.floor ?? "—")}, Diện tích ${formatArea(safeNonNegative(household.area))} m²)
                 • Kỳ phí gần nhất: <strong data-period-label>${escapeHtml(latestResidentPeriod)}</strong>`
              : `<strong>Tài khoản chưa gắn hộ gia đình.</strong> Vui lòng liên hệ Ban Quản trị để liên kết căn hộ.`
          }
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn btn-outline btn-sm" id="dash-refresh-btn">Làm mới</button>
          <button type="button" class="btn btn-primary btn-sm" id="dash-pay-btn">Xem công nợ &amp; Chuyển khoản</button>
          <button type="button" class="btn btn-outline btn-sm" id="dash-ticket-btn">Gửi yêu cầu / Phản ánh</button>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Số thành viên đang cư trú</div>
          <div class="kpi-value">${memberCount}</div>
          <div class="kpi-meta">Nhân khẩu thường trú &amp; tạm trú</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Tổng công nợ hiện tại</div>
          <div class="kpi-value ${totalDebt > 0 ? "text-danger" : "text-success"}">${formatVnd(totalDebt)} đ</div>
          <div class="kpi-meta">${totalDebt > 0 ? "Khoản phí bắt buộc chưa hoàn tất" : "Không có công nợ tồn đọng"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Tổng đã thanh toán</div>
          <div class="kpi-value text-success">${formatVnd(totalPaid)} đ</div>
          <div class="kpi-meta">Bao gồm phí định kỳ &amp; quỹ đóng góp</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Chuyển khoản chờ đối soát / Ticket</div>
          <div class="kpi-value">${pendingTransfers} / ${openTickets}</div>
          <div class="kpi-meta">Giao dịch chờ duyệt • Yêu cầu đang mở</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Biểu đồ nghĩa vụ phí gần nhất</h3>
              <p class="card-subtitle">So sánh Phải thu, Đã nộp và Còn nợ của hộ theo từng kỳ</p>
            </div>
            <div class="form-group" style="min-width:150px;">
              <label for="dash-trend-window">Khoảng kỳ</label>
              <select id="dash-trend-window">
                <option value="6" ${filterState.trendWindow === "6" ? "selected" : ""}>6 tháng gần nhất</option>
                <option value="3" ${filterState.trendWindow === "3" ? "selected" : ""}>3 tháng gần nhất</option>
              </select>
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
            recentNotifications.length
              ? `<div style="display:flex;flex-direction:column;gap:10px;">
                  ${recentNotifications
                    .map(
                      (n) => `
                    <div style="padding:10px 12px;border:1px solid var(--border);border-radius:8px;background:var(--surface-alt);">
                      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap;">
                        <strong style="overflow-wrap:anywhere;">${escapeHtml(n.title)}</strong>
                        <span class="badge badge-info">${escapeHtml(notiTypeLabel(n.type))}</span>
                      </div>
                      <div class="muted" style="font-size:12px;margin-top:4px;">${formatDateTime(n.created_at)}</div>
                    </div>`
                    )
                    .join("")}
                </div>`
              : `<div class="empty-state" data-empty-state="resident-notifications">Chưa có thông báo mới.</div>`
          }
        </div>
      </div>
    `;

    document.getElementById("dash-refresh-btn").onclick = loadDashboard;
    document.getElementById("dash-pay-btn").onclick = () => navigate("billing");
    document.getElementById("dash-ticket-btn").onclick = () => navigate("tickets");
    document.getElementById("dash-noti-btn").onclick = () => navigate("notifications");

    const drawResidentTrend = () => {
      const limit = Number(filterState.trendWindow) || 6;
      const sliced = monthlyTrend.slice(-limit);
      renderGroupedBarChart(document.getElementById("resident-trend-chart"), {
        labels: sliced.map((m) => formatPeriodLabel(m.month)),
        series: [
          { name: "Phải thu", color: "#1d4ed8", values: sliced.map((m) => safeNonNegative(m.receivable)) },
          { name: "Đã nộp", color: "#059669", values: sliced.map((m) => safeNonNegative(m.collected)) },
          { name: "Còn nợ", color: "#dc2626", values: sliced.map((m) => safeNonNegative(m.remaining)) },
        ],
        formatValue: (v) => `${formatVnd(v)} đ`,
        formatAxisValue: formatAxisVnd,
        emptyMessage: "Chưa có dữ liệu hóa đơn trong khoảng kỳ đã chọn.",
      });
    };

    const windowSel = document.getElementById("dash-trend-window");
    if (windowSel) {
      windowSel.addEventListener("change", (e) => {
        filterState.trendWindow = e.target.value;
        drawResidentTrend();
      });
    }
    drawResidentTrend();
  }

  function renderStaffDashboard(data) {
    const isAdmin = user.role === "ADMIN_BQT";
    const kpis = data?.kpis || {};
    const latestMonth = data?.latest_month || "";
    const periodLabel = formatPeriodLabel(latestMonth);
    const charts = data?.charts || {};
    const allPayments = Array.isArray(data?.recent_payments) ? data.recent_payments : [];

    const aptOccupied = safeInt(kpis.apartments_occupied);
    const aptTotal = safeInt(kpis.apartments_total);
    const hhActive = safeInt(kpis.households_active);
    const resActive = safeInt(kpis.residents_active);
    const monthReceivable = safeNonNegative(kpis.month_receivable);
    const monthCollected = safeNonNegative(kpis.month_collected);
    const monthRemaining = safeNonNegative(kpis.month_remaining);
    const collectionRate = safePercentText(kpis.collection_rate_pct);
    const voluntaryTotal = safeNonNegative(kpis.voluntary_total);
    const pendingRecon = safeInt(kpis.pending_reconciliation);
    const pendingTickets = safeInt(kpis.pending_tickets);
    const pendingAccounts = safeInt(kpis.pending_accounts);
    const securityAlerts = safeInt(kpis.security_alerts);

    const st = charts.invoice_status || {};
    const invPaid = safeInt(st.PAID);
    const invPartial = safeInt(st.PARTIAL);
    const invUnpaid = safeInt(st.UNPAID);
    const totalInv = invPaid + invPartial + invUnpaid;

    const fifthKpiHtml = isAdmin
      ? `
        <div class="kpi-card" data-kpi-scope="admin-queue">
          <div class="kpi-label">Việc cần xử lý &amp; Cảnh báo</div>
          <div class="kpi-value ${securityAlerts > 0 ? "text-warning" : ""}">${pendingTickets + pendingAccounts + pendingRecon}</div>
          <div class="kpi-meta">Ticket: ${pendingTickets} • TK chờ: ${pendingAccounts} • Chờ đối soát: ${pendingRecon} • Cảnh báo: ${securityAlerts}</div>
        </div>
      `
      : `
        <div class="kpi-card" data-kpi-scope="treasurer-queue">
          <div class="kpi-label">Chuyển khoản chờ đối soát</div>
          <div class="kpi-value ${pendingRecon > 0 ? "text-warning" : "text-success"}">${pendingRecon}</div>
          <div class="kpi-meta">${pendingRecon > 0 ? "Cần Thủ quỹ kiểm tra và xác nhận" : "Không có giao dịch chờ đối soát"}</div>
        </div>
      `;

    const secondLowerCardHtml = isAdmin
      ? `
        <div class="card" data-chart-scope="admin-demographics">
          <div class="card-header">
            <div>
              <h3 class="card-title">Cơ cấu nhân khẩu &amp; Tình trạng cư trú</h3>
              <p class="card-subtitle">Thống kê phục vụ quản trị dân cư &amp; báo cáo Chính quyền</p>
            </div>
          </div>
          <div id="chart-demographics"></div>
        </div>
      `
      : `
        <div class="card" data-chart-scope="treasurer-summary">
          <div class="card-header">
            <div>
              <h3 class="card-title">Tiến độ thu kỳ ${escapeHtml(periodLabel)}</h3>
              <p class="card-subtitle">Đối chiếu nhanh Phải thu, Thực thu và Công nợ kỳ hiện tại</p>
            </div>
            <button type="button" class="btn btn-outline btn-sm" id="dash-open-reports-btn">Xem báo cáo chi tiết</button>
          </div>
          <div id="chart-treasurer-summary"></div>
        </div>
      `;

    container.innerHTML = `
      <div class="card" data-dashboard-role="${escapeHtml(user.role)}" data-latest-month="${escapeHtml(latestMonth)}" style="padding:14px 18px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
        <div>
          <strong>Tác vụ điều hành nhanh</strong>
          <span class="muted"> — Kỳ thu gần nhất: <strong data-period-label>${escapeHtml(periodLabel)}</strong>${totalInv === 0 ? " (chưa phát sinh hóa đơn)" : ""}</span>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn btn-outline btn-sm" id="dash-refresh-btn">Làm mới</button>
          <button type="button" class="btn btn-primary btn-sm" id="qa-collect">Thu phí nhanh tại quầy</button>
          <button type="button" class="btn btn-outline btn-sm" id="qa-billing">Lập kỳ &amp; Chốt sổ</button>
          ${!isAdmin ? `<button type="button" class="btn btn-outline btn-sm" id="qa-reports">Báo cáo tài chính</button>` : ""}
          ${isAdmin ? `<button type="button" class="btn btn-outline btn-sm" id="qa-tickets">Duyệt Ticket (${pendingTickets})</button>` : ""}
          ${isAdmin ? `<button type="button" class="btn btn-outline btn-sm" id="qa-accounts">Duyệt Tài khoản (${pendingAccounts})</button>` : ""}
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Căn hộ &amp; Hộ cư trú</div>
          <div class="kpi-value">${aptOccupied} / ${aptTotal}</div>
          <div class="kpi-meta">${hhActive} hộ hoạt động • ${resActive} nhân khẩu</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Phải thu bắt buộc (Kỳ ${escapeHtml(periodLabel)})</div>
          <div class="kpi-value">${formatVnd(monthReceivable)} đ</div>
          <div class="kpi-meta">Tỷ lệ hoàn thành: <strong>${collectionRate}%</strong></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Đã thu / Còn nợ (Kỳ ${escapeHtml(periodLabel)})</div>
          <div class="kpi-value text-success">${formatVnd(monthCollected)} đ</div>
          <div class="kpi-meta ${monthRemaining > 0 ? "text-danger" : "text-success"}">Còn nợ: <strong>${formatVnd(monthRemaining)} đ</strong></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Tổng Quỹ đóng góp tự nguyện</div>
          <div class="kpi-value" style="color:var(--primary);">${formatVnd(voluntaryTotal)} đ</div>
          <div class="kpi-meta">Chuyển khoản chờ đối soát: <strong>${pendingRecon}</strong></div>
        </div>
        ${fifthKpiHtml}
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Biểu đồ thu phí bắt buộc theo kỳ</h3>
              <p class="card-subtitle">Tổng hợp Phải thu, Đã thu và Còn nợ từng kỳ (VNĐ)</p>
            </div>
            <div class="form-group" style="min-width:150px;">
              <label for="dash-trend-window">Khoảng kỳ</label>
              <select id="dash-trend-window">
                <option value="6" ${filterState.trendWindow === "6" ? "selected" : ""}>6 tháng gần nhất</option>
                <option value="3" ${filterState.trendWindow === "3" ? "selected" : ""}>3 tháng gần nhất</option>
              </select>
            </div>
          </div>
          <div id="chart-monthly-trend"></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Trạng thái hóa đơn kỳ ${escapeHtml(periodLabel)}</h3>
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

        ${secondLowerCardHtml}
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Giao dịch thu tiền &amp; chuyển khoản gần đây</h3>
            <p class="card-subtitle">Cập nhật theo thời gian thực khi Thủ quỹ ghi nhận hoặc cư dân gửi chuyển khoản</p>
          </div>
          <div class="form-group" style="min-width:170px;">
            <label for="dash-payment-status">Lọc trạng thái</label>
            <select id="dash-payment-status">
              <option value="" ${filterState.paymentStatus === "" ? "selected" : ""}>Tất cả trạng thái</option>
              <option value="CONFIRMED" ${filterState.paymentStatus === "CONFIRMED" ? "selected" : ""}>Đã xác nhận</option>
              <option value="PENDING_RECONCILIATION" ${filterState.paymentStatus === "PENDING_RECONCILIATION" ? "selected" : ""}>Chờ đối soát</option>
            </select>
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
            <tbody id="dash-payments-tbody"></tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("dash-refresh-btn").onclick = loadDashboard;
    document.getElementById("qa-collect").onclick = () => navigate("billing");
    document.getElementById("qa-billing").onclick = () => navigate("billing");
    const qr = document.getElementById("qa-reports");
    if (qr) qr.onclick = () => navigate("reports");
    const openRepBtn = document.getElementById("dash-open-reports-btn");
    if (openRepBtn) openRepBtn.onclick = () => navigate("reports");
    const qt = document.getElementById("qa-tickets");
    if (qt) qt.onclick = () => navigate("tickets");
    const qa = document.getElementById("qa-accounts");
    if (qa) qa.onclick = () => navigate("accounts");

    const trendAll = Array.isArray(charts.monthly_trend) ? charts.monthly_trend : [];
    const drawTrend = () => {
      const limit = Number(filterState.trendWindow) || 6;
      const sliced = trendAll.slice(-limit);
      renderGroupedBarChart(document.getElementById("chart-monthly-trend"), {
        labels: sliced.map((m) => formatPeriodLabel(m.month)),
        series: [
          { name: "Phải thu", color: "#1d4ed8", values: sliced.map((m) => safeNonNegative(m.receivable)) },
          { name: "Đã thu", color: "#059669", values: sliced.map((m) => safeNonNegative(m.collected)) },
          { name: "Còn nợ", color: "#dc2626", values: sliced.map((m) => safeNonNegative(m.remaining)) },
        ],
        formatValue: (v) => `${formatVnd(v)} đ`,
        formatAxisValue: formatAxisVnd,
        emptyMessage: "Chưa có dữ liệu thu phí trong khoảng kỳ đã chọn.",
      });
    };

    const trendSel = document.getElementById("dash-trend-window");
    if (trendSel) {
      trendSel.addEventListener("change", (e) => {
        filterState.trendWindow = e.target.value;
        drawTrend();
      });
    }
    drawTrend();

    renderDonutChart(document.getElementById("chart-invoice-status"), {
      centerLabel: "Hóa đơn",
      centerValue: `${totalInv}`,
      segments: [
        { label: "Đã đóng đủ", value: invPaid, color: "#059669" },
        { label: "Đóng một phần", value: invPartial, color: "#d97706" },
        { label: "Chưa đóng", value: invUnpaid, color: "#dc2626" },
      ],
      formatValue: (v) => `${v} HĐ`,
      emptyMessage: `Chưa có hóa đơn phát hành cho kỳ ${periodLabel}.`,
    });

    const volFunds = Array.isArray(charts.voluntary_by_fund) ? charts.voluntary_by_fund : [];
    const fundColors = ["#0284c7", "#059669", "#7c3aed", "#d97706"];
    renderHorizontalBars(document.getElementById("chart-voluntary-funds"), {
      items: volFunds.map((f, idx) => ({
        label: f.name || "Quỹ tự nguyện",
        value: safeNonNegative(f.amount),
        color: fundColors[idx % fundColors.length],
      })),
      formatValue: (v) => `${formatVnd(v)} đ`,
      emptyMessage: "Chưa có khoản đóng góp quỹ tự nguyện đã xác nhận.",
    });

    if (isAdmin) {
      const demo = charts.demographics || {};
      renderHorizontalBars(document.getElementById("chart-demographics"), {
        items: [
          { label: "Thường trú", value: safeInt(demo.THUONG_TRU), color: "#059669" },
          { label: "Tạm trú", value: safeInt(demo.TAM_TRU), color: "#0ea5e9" },
          { label: "Tạm vắng", value: safeInt(demo.TAM_VANG), color: "#d97706" },
          { label: "Trẻ em (< 18 tuổi)", value: safeInt(demo.CHILDREN_U18), color: "#6366f1" },
          { label: "Độ tuổi lao động (18–59)", value: safeInt(demo.ADULT_18_59), color: "#1d4ed8" },
          { label: "Người cao tuổi (≥ 60)", value: safeInt(demo.SENIOR_60P), color: "#0f766e" },
        ],
        formatValue: (v) => `${v} người`,
        emptyMessage: "Chưa có dữ liệu nhân khẩu đang cư trú.",
      });
    } else {
      renderHorizontalBars(document.getElementById("chart-treasurer-summary"), {
        items: [
          { label: `Phải thu kỳ ${periodLabel}`, value: monthReceivable, color: "#1d4ed8" },
          { label: `Đã thu kỳ ${periodLabel}`, value: monthCollected, color: "#059669" },
          { label: `Còn nợ kỳ ${periodLabel}`, value: monthRemaining, color: "#dc2626" },
          { label: "Tổng quỹ tự nguyện đã xác nhận", value: voluntaryTotal, color: "#0284c7" },
        ],
        formatValue: (v) => `${formatVnd(v)} đ`,
        emptyMessage: `Chưa có số liệu thu phí cho kỳ ${periodLabel}.`,
      });
    }

    const renderRecentPayments = () => {
      const tbody = document.getElementById("dash-payments-tbody");
      if (!tbody) return;
      const filtered = filterState.paymentStatus
        ? allPayments.filter((p) => String(p.status || "").toUpperCase() === filterState.paymentStatus)
        : allPayments;
      tbody.innerHTML = filtered.length
        ? filtered
            .map(
              (p) => `
          <tr>
            <td class="mono fw-600">${escapeHtml(p.receipt_code || "—")}</td>
            <td>${escapeHtml(p.household_code || "—")} (Căn ${escapeHtml(p.apartment_number || "—")})</td>
            <td>${escapeHtml(p.fee_name || "—")}</td>
            <td>${renderBadge(p.method)}</td>
            <td class="num fw-600">${formatVnd(safeNonNegative(p.amount))}</td>
            <td>${formatDateTime(p.paid_at)}</td>
            <td>${renderBadge(p.status)}</td>
          </tr>`
            )
            .join("")
        : `<tr data-empty-state="recent-payments" data-filtered="${filterState.paymentStatus ? "true" : "false"}">
            <td colspan="7" class="empty-state">
              <div>${filterState.paymentStatus ? "Không có giao dịch nào khớp bộ lọc trạng thái." : "Chưa có giao dịch nào."}</div>
              ${filterState.paymentStatus ? `<button type="button" class="btn btn-outline btn-sm" style="margin-top:8px;" id="dash-clear-pay-filter">Xóa bộ lọc</button>` : ""}
            </td>
          </tr>`;

      const clearBtn = document.getElementById("dash-clear-pay-filter");
      if (clearBtn) {
        clearBtn.onclick = () => {
          filterState.paymentStatus = "";
          const sel = document.getElementById("dash-payment-status");
          if (sel) sel.value = "";
          renderRecentPayments();
        };
      }
    };

    const paySel = document.getElementById("dash-payment-status");
    if (paySel) {
      paySel.addEventListener("change", (e) => {
        filterState.paymentStatus = e.target.value;
        renderRecentPayments();
      });
    }
    renderRecentPayments();
  }

  await loadDashboard();
}
