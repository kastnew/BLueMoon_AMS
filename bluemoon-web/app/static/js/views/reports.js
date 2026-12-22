/**
 * Màn hình Thống kê Tài chính & Báo cáo Hành chính cho Chính quyền (UC016)
 */

import { apiRequest, buildQuery, isNetworkError } from "../api.js";
import { renderDonutChart, renderHorizontalBars } from "../charts.js";
import {
  escapeHtml,
  formatBillingMonth,
  formatDate,
  formatDateTime,
  formatVnd,
  printHtml,
  renderBadge,
  showToast,
} from "../utils.js";

function parseFilenameFromDisposition(headerValue, fallbackName) {
  if (!headerValue) return fallbackName;
  const utf8Match = headerValue.match(/filename\*=UTF-8''([^;]+)/i);
  if (utf8Match && utf8Match[1]) {
    try {
      return decodeURIComponent(utf8Match[1].trim());
    } catch {
      return utf8Match[1].trim();
    }
  }
  const plainMatch = headerValue.match(/filename="?([^";]+)"?/i);
  if (plainMatch && plainMatch[1]) {
    return plainMatch[1].trim();
  }
  return fallbackName;
}

async function downloadReportCsv(url, fallbackName) {
  let res;
  try {
    res = await fetch(url, { credentials: "same-origin" });
  } catch {
    throw new Error("Không thể kết nối tới máy chủ để tải file CSV. Vui lòng thử lại.");
  }

  if (!res.ok) {
    let errMsg = `Xuất CSV thất bại (Mã ${res.status}).`;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      try {
        const data = await res.json();
        if (data && data.error) errMsg = data.error;
      } catch {
        // ignore JSON parse error
      }
    }
    if (res.status === 401) {
      await apiRequest("/api/auth/me").catch(() => {});
      const authErr = new Error(errMsg);
      authErr.status = 401;
      throw authErr;
    }
    const err = new Error(errMsg);
    err.status = res.status;
    throw err;
  }

  const blob = await res.blob();
  const filename = parseFilenameFromDisposition(res.headers.get("content-disposition"), fallbackName);
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

function setInlineError(el, message, errorType = "validation") {
  if (!el) return;
  if (!message) {
    el.hidden = true;
    el.innerHTML = "";
    el.removeAttribute("data-error-type");
    return;
  }
  el.hidden = false;
  el.dataset.errorType = errorType;
  el.innerHTML = `<strong>Lỗi bộ lọc:</strong> ${escapeHtml(message)}`;
}

export async function renderReportsView(container, { user }) {
  const isAdmin = user.role === "ADMIN_BQT";
  let currentTab = "financial";

  container.innerHTML = `
    <div class="tabs-bar" role="tablist">
      <button type="button" class="tab-btn active" data-rtab="financial">Thống kê Tài chính</button>
      ${isAdmin ? `<button type="button" class="tab-btn" data-rtab="admin">Báo cáo Hành chính (Chính quyền)</button>` : ""}
    </div>
    <div id="rep-tab-body"></div>
  `;

  const bodyEl = document.getElementById("rep-tab-body");
  const tabs = container.querySelectorAll("[data-rtab]");
  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      currentTab = btn.dataset.rtab;
      tabs.forEach((b) => b.classList.toggle("active", b === btn));
      renderTab();
    });
  });

  async function renderTab() {
    if (currentTab === "financial") await renderFinancialTab();
    else await renderAdminReportTab();
  }

  async function renderFinancialTab() {
    bodyEl.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group">
              <label for="fin-filter-mode">Chế độ lọc kỳ</label>
              <select id="fin-filter-mode">
                <option value="single">Theo một tháng</option>
                <option value="range">Theo khoảng tháng</option>
              </select>
            </div>
            <div class="form-group" id="fin-single-group">
              <label for="fin-single-month">Kỳ báo cáo (Tháng)</label>
              <input type="month" id="fin-single-month" value="2026-11" />
            </div>
            <div class="form-group" id="fin-from-group" hidden>
              <label for="fin-from-month">Từ kỳ (Tháng)</label>
              <input type="month" id="fin-from-month" value="2026-11" />
            </div>
            <div class="form-group" id="fin-to-group" hidden>
              <label for="fin-to-month">Đến kỳ (Tháng)</label>
              <input type="month" id="fin-to-month" value="2026-11" />
            </div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-outline" id="fin-5y-btn">Tổng hợp 5 năm</button>
            <button type="button" class="btn btn-primary" id="fin-run-btn">Xem thống kê</button>
            <button type="button" class="btn btn-outline" id="fin-csv-btn">Xuất CSV đầy đủ</button>
            <button type="button" class="btn btn-outline" id="fin-print-btn">In / Xuất PDF</button>
          </div>
        </div>
        <div id="fin-filter-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
        <div id="fin-report-content"></div>
      </div>
    `;

    const modeEl = document.getElementById("fin-filter-mode");
    const singleGroup = document.getElementById("fin-single-group");
    const fromGroup = document.getElementById("fin-from-group");
    const toGroup = document.getElementById("fin-to-group");
    const singleMonthEl = document.getElementById("fin-single-month");
    const fromMonthEl = document.getElementById("fin-from-month");
    const toMonthEl = document.getElementById("fin-to-month");
    const filterErrorEl = document.getElementById("fin-filter-error");
    const contentEl = document.getElementById("fin-report-content");
    const runBtn = document.getElementById("fin-run-btn");
    const fiveYearBtn = document.getElementById("fin-5y-btn");
    const csvBtn = document.getElementById("fin-csv-btn");
    const printBtn = document.getElementById("fin-print-btn");

    let lastLoadedFilterKey = "";

    function syncFinFilterMode(preserveValue = true) {
      const isRange = modeEl.value === "range";
      singleGroup.hidden = isRange;
      fromGroup.hidden = !isRange;
      toGroup.hidden = !isRange;
      if (preserveValue) {
        if (isRange) {
          const currentSingle = singleMonthEl.value || "2026-11";
          if (!fromMonthEl.value) fromMonthEl.value = currentSingle;
          if (!toMonthEl.value) toMonthEl.value = currentSingle;
        } else if (fromMonthEl.value) {
          singleMonthEl.value = fromMonthEl.value;
        }
      }
      setInlineError(filterErrorEl, "");
    }

    modeEl.addEventListener("change", () => syncFinFilterMode(true));
    [singleMonthEl, fromMonthEl, toMonthEl].forEach((input) => {
      input.addEventListener("input", () => setInlineError(filterErrorEl, ""));
    });
    syncFinFilterMode(false);

    function getFinFilterState() {
      const mode = modeEl.value;
      if (mode === "range") {
        const fm = (fromMonthEl.value || "").trim();
        const tm = (toMonthEl.value || "").trim();
        if (!fm || !tm) {
          return { ok: false, error: "Vui lòng chọn đầy đủ Từ kỳ và Đến kỳ." };
        }
        if (fm > tm) {
          return { ok: false, error: "Từ kỳ không được sau Đến kỳ." };
        }
        return {
          ok: true,
          mode,
          params: { from_month: fm, to_month: tm },
          key: `range:${fm}:${tm}`,
        };
      }
      const bm = (singleMonthEl.value || "").trim();
      if (!bm) {
        return { ok: false, error: "Vui lòng chọn tháng báo cáo." };
      }
      return {
        ok: true,
        mode,
        params: { billing_month: bm },
        key: `single:${bm}`,
      };
    }

    function setFinBusy(busy) {
      runBtn.disabled = busy;
      fiveYearBtn.disabled = busy;
      csvBtn.disabled = busy;
      printBtn.disabled = busy;
    }

    async function loadFin() {
      const filter = getFinFilterState();
      if (!filter.ok) {
        setInlineError(filterErrorEl, filter.error, "validation");
        showToast(filter.error, "error");
        return false;
      }
      setInlineError(filterErrorEl, "");
      setFinBusy(true);
      lastLoadedFilterKey = "";
      contentEl.innerHTML = `<div class="empty-state" data-loading-state="financial">Đang tải thống kê tài chính...</div>`;

      try {
        const rep = await apiRequest(`/api/reports/financial${buildQuery(filter.params)}`);
        const periodText = rep.period_label || formatBillingMonth(rep.billing_month);
        const filterModeText = filter.mode === "range" ? "Lọc theo khoảng tháng" : "Lọc theo một tháng";
        const currentLabel = rep.current_balance_label || "Công nợ hiện hành";
        const closingLabel = rep.closing_snapshot_label || "Số liệu tại lúc chốt";
        const closedSnapshots = Array.isArray(rep.closed_snapshots) ? rep.closed_snapshots : [];
        const printedAt = formatDateTime(new Date().toISOString());
        lastLoadedFilterKey = filter.key;
        contentEl.innerHTML = `
          <div id="fin-printable" data-filter-key="${escapeHtml(filter.key)}" data-period-label="${escapeHtml(periodText)}">
            <div class="print-meta" id="fin-print-meta">
              <div><strong>Kỳ báo cáo:</strong> ${escapeHtml(periodText)} (${escapeHtml(filterModeText)})</div>
              <div><strong>Phạm vi số liệu:</strong> ${escapeHtml(currentLabel)}${closedSnapshots.length ? ` • Có ${closedSnapshots.length} kỳ đã chốt sổ (${escapeHtml(closingLabel)})` : " • Chưa có kỳ chốt sổ trong phạm vi lọc"}</div>
              <div><strong>Nguồn chi quỹ:</strong> ${escapeHtml(rep.expense_note || "Chưa có dữ liệu chi được xác minh từ BQT hoặc thủ quỹ.")}</div>
              <div><strong>Thời điểm xuất:</strong> ${escapeHtml(printedAt)}</div>
            </div>
            <div class="banner banner-info" id="fin-period-banner" style="margin-bottom:14px;">
              Kỳ báo cáo đang hiển thị: <strong>${escapeHtml(periodText)}</strong>
              (${escapeHtml(filterModeText)}) •
              <span>Số liệu tổng hợp bên dưới là <strong>${escapeHtml(currentLabel)}</strong>${closedSnapshots.length ? ` (tách riêng bảng <strong>${escapeHtml(closingLabel)}</strong> bên dưới)` : ""}.</span>
            </div>
            <h4 class="print-section-title" data-balance-section="live">${escapeHtml(currentLabel)} (${escapeHtml(periodText)})</h4>
            <div class="kpi-grid" style="margin-bottom:16px;">
              <div class="kpi-card"><div class="kpi-label">Tổng phải thu bắt buộc (${escapeHtml(periodText)})</div><div class="kpi-value" id="fin-kpi-receivable">${formatVnd(rep.mandatory_receivable)} đ</div></div>
              <div class="kpi-card"><div class="kpi-label">Đã thu bắt buộc (hiện hành)</div><div class="kpi-value text-success" id="fin-kpi-collected">${formatVnd(rep.mandatory_collected)} đ</div></div>
              <div class="kpi-card"><div class="kpi-label">Còn nợ bắt buộc (hiện hành)</div><div class="kpi-value text-danger" id="fin-kpi-remaining">${formatVnd(rep.mandatory_remaining)} đ</div></div>
              <div class="kpi-card"><div class="kpi-label">Tổng thu Quỹ tự nguyện</div><div class="kpi-value" id="fin-kpi-voluntary" style="color:var(--primary);">${formatVnd(rep.voluntary_total)} đ</div></div>
            </div>

            <div class="grid-2 no-print" style="margin-bottom:16px;">
              <div class="card">
                <h4 style="margin:0 0 10px;">Cơ cấu thu (${escapeHtml(periodText)})</h4>
                <div id="fin-donut"></div>
              </div>
              <div class="card">
                <h4 style="margin:0 0 10px;">Tổng hợp Quỹ đóng góp tự nguyện</h4>
                <div id="fin-vol-bars"></div>
              </div>
            </div>

            <h4 class="print-section-title" style="margin:0 0 8px;">I. Tổng hợp theo từng khoản thu bắt buộc — ${escapeHtml(currentLabel)}</h4>
            <div class="table-wrap" style="margin-bottom:16px;">
              <table>
                <thead><tr><th>Khoản thu</th><th class="num">Phải thu (đ)</th><th class="num">Đã thu (đ)</th><th class="num">Còn nợ (đ)</th><th class="num">Số hộ đủ</th><th class="num">Số hộ nợ</th></tr></thead>
                <tbody>
                  ${
                    rep.category_summary.length
                      ? rep.category_summary
                          .map(
                            (c) => `<tr>
                              <td class="fw-600">${escapeHtml(c.fee_name)}</td>
                              <td class="num">${formatVnd(c.receivable)}</td>
                              <td class="num text-success">${formatVnd(c.collected)}</td>
                              <td class="num text-danger">${formatVnd(c.remaining)}</td>
                              <td class="num">${c.paid_count}</td>
                              <td class="num">${c.unpaid_count}</td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="6" class="empty-state">Chưa phát hành hóa đơn cho kỳ này.</td></tr>`
                  }
                </tbody>
                <tfoot>
                  <tr>
                    <td class="fw-700">TỔNG CỘNG PHÍ BẮT BUỘC</td>
                    <td class="num fw-700">${formatVnd(rep.mandatory_receivable)}</td>
                    <td class="num fw-700 text-success">${formatVnd(rep.mandatory_collected)}</td>
                    <td class="num fw-700 text-danger">${formatVnd(rep.mandatory_remaining)}</td>
                    <td class="num"></td>
                    <td class="num"></td>
                  </tr>
                </tfoot>
              </table>
            </div>

            ${closedSnapshots.length ? `
              <h4 class="print-section-title" data-balance-section="closed" style="margin:0 0 6px;">${escapeHtml(closingLabel)} (${closedSnapshots.length} kỳ đã chốt trong phạm vi ${escapeHtml(periodText)})</h4>
              <div class="muted" style="font-size:12.5px;margin-bottom:8px;">Số liệu dưới đây được chốt cứng tại thời điểm chốt sổ lịch sử; các khoản thu bù sau thời điểm chốt chỉ làm giảm <strong>${escapeHtml(currentLabel)}</strong>.</div>
              <div class="table-wrap" style="margin-bottom:16px;">
                <table id="fin-closing-table">
                  <thead><tr><th>Kỳ thu</th><th class="num">Phải thu lúc chốt (đ)</th><th class="num">Đã thu lúc chốt (đ)</th><th class="num">Còn nợ lúc chốt (đ)</th><th>Thời điểm chốt</th></tr></thead>
                  <tbody>
                    ${closedSnapshots.map((snapshot) => `
                      <tr>
                        <td class="mono fw-600">${formatBillingMonth(snapshot.billing_month)}</td>
                        <td class="num">${formatVnd(snapshot.total_receivable)}</td>
                        <td class="num text-success">${formatVnd(snapshot.total_collected)}</td>
                        <td class="num text-danger">${formatVnd(snapshot.total_remaining)}</td>
                        <td>${formatDateTime(snapshot.closed_at)}</td>
                      </tr>
                    `).join("")}
                  </tbody>
                </table>
              </div>
            ` : ""}

            <h4 class="print-section-title" style="margin:0 0 8px;">II. Chi tiết Quỹ đóng góp tự nguyện (${escapeHtml(periodText)})</h4>
            <div class="table-wrap" style="margin-bottom:12px;">
              <table id="fin-voluntary-table">
                <thead><tr><th>Tên quỹ vận động</th><th class="num">Tổng thu (đ)</th><th class="num">Số lượt đóng góp</th><th>Số chi xác minh</th></tr></thead>
                <tbody>
                  ${
                    rep.voluntary_summary.length
                      ? rep.voluntary_summary
                          .map(
                            (vf) => `<tr>
                              <td class="fw-600">${escapeHtml(vf.fund_name)}</td>
                              <td class="num">${formatVnd(vf.collected)}</td>
                              <td class="num">${vf.donor_count}</td>
                              <td data-verified-expense="${vf.verified_expense === null || vf.verified_expense === undefined ? "missing" : "verified"}">${vf.verified_expense === null || vf.verified_expense === undefined ? "Chưa có nguồn chi xác minh" : `${formatVnd(vf.verified_expense)} đ`}</td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="4" class="empty-state">Chưa có danh mục quỹ tự nguyện.</td></tr>`
                  }
                </tbody>
                <tfoot>
                  <tr>
                    <td class="fw-700">TỔNG THU QUỸ TỰ NGUYỆN</td>
                    <td class="num fw-700" id="fin-table-voluntary-total">${formatVnd(rep.voluntary_total)}</td>
                    <td class="num"></td>
                    <td>Chưa có nguồn chi xác minh</td>
                  </tr>
                </tfoot>
              </table>
            </div>

            <div class="banner banner-warning" id="fin-expense-note" style="margin-bottom:12px;">
              <strong>Ghi chú báo cáo quỹ (UC016):</strong> ${escapeHtml(rep.expense_note)}
            </div>

            <h4 class="print-section-title" style="margin:0 0 8px;">III. Hộ còn nợ theo ${escapeHtml(currentLabel)} (${rep.debtors.length} khoản)</h4>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Kỳ thu</th><th>Mã hộ</th><th>Căn hộ</th><th>Chủ hộ</th><th>Khoản thu</th><th class="num">Phải thu (đ)</th><th class="num">Đã nộp (đ)</th><th class="num">Còn nợ (đ)</th><th>Hạn nộp</th></tr></thead>
                <tbody>
                  ${
                    rep.debtors.length
                      ? rep.debtors
                          .map(
                            (d) => `<tr>
                              <td>${formatBillingMonth(d.billing_month)}</td>
                              <td class="mono fw-600">${escapeHtml(d.household_code)}</td>
                              <td>Căn ${escapeHtml(d.apartment_number)}</td>
                              <td>${escapeHtml(d.head_name)}</td>
                              <td>${escapeHtml(d.fee_name)}</td>
                              <td class="num">${formatVnd(d.amount)}</td>
                              <td class="num text-success">${formatVnd(d.paid_amount)}</td>
                              <td class="num text-danger fw-700">${formatVnd(d.remaining_amount)}</td>
                              <td>${formatDate(d.due_date)}</td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="9" class="empty-state text-success">100% các hộ đã hoàn thành nghĩa vụ nộp phí kỳ này.</td></tr>`
                  }
                </tbody>
              </table>
            </div>
          </div>
        `;

        renderDonutChart(document.getElementById("fin-donut"), {
          centerLabel: "Phải thu",
          centerValue: `${formatVnd(rep.mandatory_receivable)} đ`,
          segments: [
            { label: "Đã thu", value: Number(rep.mandatory_collected), color: "#059669" },
            { label: "Còn nợ", value: Number(rep.mandatory_remaining), color: "#dc2626" },
          ],
          formatValue: (v) => `${formatVnd(v)} đ`,
        });
        renderHorizontalBars(document.getElementById("fin-vol-bars"), {
          items: rep.voluntary_summary.map((v) => ({
            label: `${v.fund_name} (${v.donor_count} lượt)`,
            value: Number(v.collected),
            color: "#0284c7",
          })),
          formatValue: (v) => `${formatVnd(v)} đ`,
        });
        return true;
      } catch (err) {
        if (err && err.status === 401) return false;
        const network = isNetworkError(err);
        const msg = err?.message || "Không thể tải báo cáo tài chính.";
        contentEl.innerHTML = `
          <div class="banner banner-danger" role="alert" data-error-type="${network ? "network" : "request"}">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
              <div>
                <strong>${network ? "Mất kết nối tới máy chủ" : "Không thể tải báo cáo tài chính"}</strong>
                <div>${escapeHtml(msg)}</div>
              </div>
              <button type="button" class="btn btn-outline btn-sm" id="fin-retry-btn">Thử lại</button>
            </div>
          </div>
        `;
        const retryBtn = document.getElementById("fin-retry-btn");
        if (retryBtn) retryBtn.onclick = loadFin;
        return false;
      } finally {
        setFinBusy(false);
      }
    }

    fiveYearBtn.onclick = () => {
      const now = new Date();
      const endY = now.getFullYear();
      const endM = String(now.getMonth() + 1).padStart(2, "0");
      modeEl.value = "range";
      syncFinFilterMode(false);
      fromMonthEl.value = `${endY - 5}-${endM}`;
      toMonthEl.value = `${endY}-${endM}`;
      loadFin();
    };
    runBtn.onclick = loadFin;
    csvBtn.onclick = async () => {
      const filter = getFinFilterState();
      if (!filter.ok) {
        setInlineError(filterErrorEl, filter.error, "validation");
        showToast(filter.error, "error");
        return;
      }
      setInlineError(filterErrorEl, "");
      if (filter.key !== lastLoadedFilterKey) {
        const loaded = await loadFin();
        if (!loaded) return;
      }
      setFinBusy(true);
      const originalText = csvBtn.textContent;
      csvBtn.textContent = "Đang xuất CSV...";
      try {
        await downloadReportCsv(
          `/api/reports/export${buildQuery({ kind: "FINANCIAL", ...filter.params })}`,
          "bao_cao_tai_chinh.csv"
        );
        showToast("Đã xuất file CSV khớp bộ lọc hiện tại.", "success");
      } catch (err) {
        if (err && err.status === 401) return;
        setInlineError(filterErrorEl, err.message, err.status ? "request" : "network");
        showToast(err.message, "error");
      } finally {
        csvBtn.textContent = originalText;
        setFinBusy(false);
      }
    };
    printBtn.onclick = async () => {
      const filter = getFinFilterState();
      if (!filter.ok) {
        setInlineError(filterErrorEl, filter.error, "validation");
        showToast(filter.error, "error");
        return;
      }
      setInlineError(filterErrorEl, "");
      if (filter.key !== lastLoadedFilterKey) {
        const loaded = await loadFin();
        if (!loaded) return;
      }
      const printable = document.getElementById("fin-printable");
      if (!printable) {
        showToast("Chưa có dữ liệu báo cáo để in.", "warning");
        return;
      }
      printHtml(`<h2>BÁO CÁO TÀI CHÍNH CHUNG CƯ BLUEMOON</h2>${printable.innerHTML}`);
    };
    await loadFin();
  }

  async function renderAdminReportTab() {
    const todayIso = new Date().toISOString().slice(0, 10);
    let fundItems = [];
    let fundNotice = "";
    try {
      const fundsRes = await apiRequest("/api/fee-categories?type=TU_NGUYEN");
      fundItems = fundsRes.items || [];
    } catch (err) {
      if (err && err.status === 401) return;
      fundNotice = err?.message || "Không thể tải danh sách quỹ vận động.";
    }

    bodyEl.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Trích xuất Báo cáo Hành chính cho Chính quyền / Tổ dân phố</h3>
            <p class="card-subtitle">Tuân thủ giới hạn dữ liệu cá nhân theo Nghị định 13/2023/NĐ-CP</p>
          </div>
        </div>
        ${fundNotice ? `<div class="banner banner-warning" style="margin-bottom:12px;">${escapeHtml(fundNotice)}</div>` : ""}
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:250px;">
              <label for="adm-rep-type">Loại báo cáo hành chính</label>
              <select id="adm-rep-type">
                <option value="CU_TRI">Danh sách Cử tri đủ tuổi bầu cử (≥ 18 tuổi)</option>
                <option value="SU_KIEN_TIEM_PHONG">Danh sách Dân cư sự kiện / Tiêm phòng (theo độ tuổi)</option>
                <option value="TAM_TRU_TAM_VANG">Báo cáo Tạm trú / Tạm vắng</option>
                <option value="QUY_TU_THIEN">Báo cáo Quỹ từ thiện công khai (ẩn CCCD/SĐT)</option>
              </select>
            </div>
            <div class="form-group" id="adm-ref-group">
              <label for="adm-ref-date">Ngày tham chiếu (bầu cử / sự kiện)</label>
              <input type="date" id="adm-ref-date" value="${todayIso}" />
            </div>
            <div class="form-group" id="adm-age-group" hidden>
              <label>Khoảng tuổi (Từ – Đến)</label>
              <div style="display:flex;gap:6px;">
                <input type="number" id="adm-min-age" value="0" min="0" max="120" style="width:78px;" />
                <input type="number" id="adm-max-age" value="15" min="0" max="120" style="width:78px;" />
              </div>
            </div>
            <div class="form-group" id="adm-range-group" hidden>
              <label>Khoảng thời gian tạm trú/vắng</label>
              <div style="display:flex;gap:6px;">
                <input type="date" id="adm-from-date" value="2026-01-01" />
                <input type="date" id="adm-to-date" value="2027-12-31" />
              </div>
            </div>
            <div class="form-group" id="adm-fund-group" hidden>
              <label for="adm-fund-id">Đợt vận động quỹ</label>
              <select id="adm-fund-id">
                <option value="">Tất cả các quỹ</option>
                ${fundItems.map((f) => `<option value="${f.id}">${escapeHtml(f.name)}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-primary" id="adm-run-btn">Trích xuất xem trước</button>
            <button type="button" class="btn btn-outline" id="adm-csv-btn">Xuất file CSV</button>
            <button type="button" class="btn btn-outline" id="adm-print-btn">In báo cáo</button>
          </div>
        </div>
        <div id="adm-filter-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
        <div id="adm-report-content"></div>
      </div>
    `;

    const typeSel = document.getElementById("adm-rep-type");
    const filterErrorEl = document.getElementById("adm-filter-error");
    const contentEl = document.getElementById("adm-report-content");
    const runBtn = document.getElementById("adm-run-btn");
    const csvBtn = document.getElementById("adm-csv-btn");
    const printBtn = document.getElementById("adm-print-btn");

    function syncFilters() {
      const t = typeSel.value;
      document.getElementById("adm-ref-group").hidden = !(t === "CU_TRI" || t === "SU_KIEN_TIEM_PHONG");
      document.getElementById("adm-age-group").hidden = t !== "SU_KIEN_TIEM_PHONG";
      document.getElementById("adm-range-group").hidden = t !== "TAM_TRU_TAM_VANG";
      document.getElementById("adm-fund-group").hidden = t !== "QUY_TU_THIEN";
      setInlineError(filterErrorEl, "");
    }
    typeSel.onchange = syncFilters;
    syncFilters();

    const ADMIN_REPORT_TITLES = {
      CU_TRI: "Danh sách Cử tri đủ tuổi bầu cử (≥ 18 tuổi)",
      SU_KIEN_TIEM_PHONG: "Danh sách Dân cư sự kiện / Tiêm phòng",
      TAM_TRU_TAM_VANG: "Báo cáo Tạm trú / Tạm vắng",
      QUY_TU_THIEN: "Báo cáo Quỹ từ thiện công khai",
    };
    let lastLoadedAdminKey = "";

    function getAdminFilterState() {
      const reportType = typeSel.value;
      const refDate = document.getElementById("adm-ref-date").value;
      const minAgeRaw = document.getElementById("adm-min-age").value;
      const maxAgeRaw = document.getElementById("adm-max-age").value;
      const fromDate = document.getElementById("adm-from-date").value;
      const toDate = document.getElementById("adm-to-date").value;
      const fundId = document.getElementById("adm-fund-id").value;

      if (reportType === "SU_KIEN_TIEM_PHONG" && minAgeRaw !== "" && maxAgeRaw !== "" && Number(minAgeRaw) > Number(maxAgeRaw)) {
        return { ok: false, error: "Tuổi tối thiểu không được lớn hơn tuổi tối đa." };
      }
      if (reportType === "TAM_TRU_TAM_VANG" && fromDate && toDate && fromDate > toDate) {
        return { ok: false, error: "Từ ngày không được sau Đến ngày." };
      }

      const params = {
        report_type: reportType,
        reference_date: refDate,
        min_age: minAgeRaw,
        max_age: maxAgeRaw,
        from_date: fromDate,
        to_date: toDate,
        fee_category_id: fundId,
      };
      return {
        ok: true,
        params,
        key: JSON.stringify(params),
      };
    }

    function setAdminBusy(busy) {
      runBtn.disabled = busy;
      csvBtn.disabled = busy;
      printBtn.disabled = busy;
    }

    async function loadAdminRep() {
      const filter = getAdminFilterState();
      if (!filter.ok) {
        setInlineError(filterErrorEl, filter.error, "validation");
        showToast(filter.error, "error");
        return false;
      }
      setInlineError(filterErrorEl, "");
      setAdminBusy(true);
      lastLoadedAdminKey = "";
      contentEl.innerHTML = `<div class="empty-state" data-loading-state="admin">Đang trích xuất báo cáo hành chính...</div>`;

      try {
        const res = await apiRequest(`/api/reports/admin${buildQuery(filter.params)}`);
        const titleText = ADMIN_REPORT_TITLES[res.report_type] || res.report_type;
        const printedAt = formatDateTime(new Date().toISOString());
        lastLoadedAdminKey = filter.key;
        if (res.report_type === "QUY_TU_THIEN") {
          contentEl.innerHTML = `
            <div id="adm-printable" data-filter-key="${escapeHtml(filter.key)}">
              <div class="print-meta">
                <div><strong>Loại báo cáo:</strong> ${escapeHtml(titleText)}</div>
                <div><strong>Tổng thu đã xác nhận:</strong> ${formatVnd(res.collected_total)} đ (${res.count} khoản) • <strong>Số chi xác minh:</strong> Chưa có nguồn chi xác minh</div>
                <div><strong>Ghi chú:</strong> ${escapeHtml(res.expense_note)} ${escapeHtml(res.privacy_note)}</div>
                <div><strong>Thời điểm xuất:</strong> ${escapeHtml(printedAt)}</div>
              </div>
              <div class="banner banner-info" style="margin-bottom:10px;">
                Tổng thu đã xác nhận <strong>${formatVnd(res.collected_total)} đ</strong>
                từ <strong>${res.count}</strong> khoản đóng góp.
                ${escapeHtml(res.expense_note)} ${escapeHtml(res.privacy_note)}
              </div>
              <div class="table-wrap">
              <table>
                <thead><tr><th>Mã BL</th><th>Quỹ vận động</th><th>Hộ / Căn hộ</th><th>Đại diện</th><th>CCCD (ẩn)</th><th>SĐT (ẩn)</th><th class="num">Số tiền (đ)</th><th>Thời điểm</th></tr></thead>
                <tbody>
                  ${
                    res.items.length
                      ? res.items
                          .map(
                            (it) => `<tr>
                              <td class="mono">${escapeHtml(it.receipt_code)}</td>
                              <td>${escapeHtml(it.fund_name)}</td>
                              <td>${escapeHtml(it.household_code)} (Căn ${escapeHtml(it.apartment_number)})</td>
                              <td>${escapeHtml(it.head_name)}</td>
                              <td class="mono">${escapeHtml(it.masked_id || "—")}</td>
                              <td class="mono">${escapeHtml(it.masked_phone || "—")}</td>
                              <td class="num fw-700">${formatVnd(it.amount)}</td>
                              <td>${formatDateTime(it.paid_at)}</td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="8" class="empty-state">Không có dữ liệu phù hợp.</td></tr>`
                  }
                </tbody>
              </table>
              </div>
            </div>
          `;
        } else {
          contentEl.innerHTML = `
            <div id="adm-printable" data-filter-key="${escapeHtml(filter.key)}">
              <div class="print-meta">
                <div><strong>Loại báo cáo:</strong> ${escapeHtml(titleText)}</div>
                <div><strong>Ngày tham chiếu:</strong> ${formatDate(res.reference_date)} • <strong>Tổng số bản ghi:</strong> ${res.count}</div>
                <div><strong>Quyền riêng tư:</strong> ${escapeHtml(res.privacy_note || "")}</div>
                <div><strong>Thời điểm xuất:</strong> ${escapeHtml(printedAt)}</div>
              </div>
              <div class="banner banner-info" style="margin-bottom:10px;">
                Tổng số bản ghi phù hợp: <strong>${res.count}</strong> • Ngày tham chiếu: <strong>${formatDate(res.reference_date)}</strong>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Họ và tên</th><th>Căn hộ / Mã hộ</th><th>Ngày sinh</th><th>Giới tính</th><th>Trạng thái</th><th>Ghi chú đối chiếu</th></tr></thead>
                  <tbody>
                    ${
                      res.items.length
                        ? res.items
                            .map(
                              (it) => `<tr>
                                <td class="fw-600">${escapeHtml(it.full_name)}</td>
                                <td>Căn ${escapeHtml(it.apartment_number)} (${escapeHtml(it.household_code)})</td>
                                <td>${formatDate(it.date_of_birth)}</td>
                                <td>${escapeHtml(it.gender || "—")}</td>
                                <td>${renderBadge(it.status)}</td>
                                <td>${escapeHtml(it.note)}</td>
                              </tr>`
                            )
                            .join("")
                        : `<tr><td colspan="6" class="empty-state">Không có dữ liệu phù hợp tiêu chí lọc.</td></tr>`
                    }
                  </tbody>
                </table>
              </div>
            </div>
          `;
        }
        return true;
      } catch (err) {
        if (err && err.status === 401) return false;
        const network = isNetworkError(err);
        contentEl.innerHTML = `
          <div class="banner banner-danger" role="alert" data-error-type="${network ? "network" : "request"}">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
              <div>
                <strong>${network ? "Mất kết nối tới máy chủ" : "Không thể tải báo cáo hành chính"}</strong>
                <div>${escapeHtml(err?.message || "Đã xảy ra lỗi khi trích xuất báo cáo.")}</div>
              </div>
              <button type="button" class="btn btn-outline btn-sm" id="adm-retry-btn">Thử lại</button>
            </div>
          </div>
        `;
        const retryBtn = document.getElementById("adm-retry-btn");
        if (retryBtn) retryBtn.onclick = loadAdminRep;
        return false;
      } finally {
        setAdminBusy(false);
      }
    }

    runBtn.onclick = loadAdminRep;
    csvBtn.onclick = async () => {
      const filter = getAdminFilterState();
      if (!filter.ok) {
        setInlineError(filterErrorEl, filter.error, "validation");
        showToast(filter.error, "error");
        return;
      }
      setInlineError(filterErrorEl, "");
      if (filter.key !== lastLoadedAdminKey) {
        const loaded = await loadAdminRep();
        if (!loaded) return;
      }
      setAdminBusy(true);
      const originalText = csvBtn.textContent;
      csvBtn.textContent = "Đang xuất CSV...";
      try {
        await downloadReportCsv(
          `/api/reports/export${buildQuery({ kind: "ADMIN", ...filter.params })}`,
          "bao_cao_hanh_chinh.csv"
        );
        showToast("Đã xuất file CSV báo cáo hành chính.", "success");
      } catch (err) {
        if (err && err.status === 401) return;
        setInlineError(filterErrorEl, err.message, err.status ? "request" : "network");
        showToast(err.message, "error");
      } finally {
        csvBtn.textContent = originalText;
        setAdminBusy(false);
      }
    };
    printBtn.onclick = async () => {
      const filter = getAdminFilterState();
      if (!filter.ok) {
        setInlineError(filterErrorEl, filter.error, "validation");
        showToast(filter.error, "error");
        return;
      }
      setInlineError(filterErrorEl, "");
      if (filter.key !== lastLoadedAdminKey) {
        const loaded = await loadAdminRep();
        if (!loaded) return;
      }
      const box = document.getElementById("adm-printable");
      if (!box) {
        showToast("Chưa có dữ liệu báo cáo để in.", "warning");
        return;
      }
      printHtml(`<h2>BÁO CÁO HÀNH CHÍNH CHUNG CƯ BLUEMOON</h2>${box.innerHTML}`);
    };
    await loadAdminRep();
  }

  await renderTab();
}
