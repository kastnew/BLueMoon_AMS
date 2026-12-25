/**
 * Màn hình Quản lý Thu phí, Thu nhanh <= 3 bước, Đối soát, Lập kỳ, Chốt sổ & Danh mục (UC010 - UC015)
 */

import { apiRequest, buildQuery, downloadFile, isNetworkError } from "../api.js";
import {
  clearFormErrors,
  closeModal,
  debounce,
  escapeHtml,
  formatArea,
  formatBillingMonth,
  formatDate,
  formatDateTime,
  formatVnd,
  openConfirm,
  openModal,
  printHtml,
  renderBadge,
  renderPagination,
  renderReceiptModal,
  showFormError,
  showToast,
} from "../utils.js";
import { renderServiceFeesTab } from "./service-fees.js";

// V2: hóa đơn gửi xe lưu số xe, hóa đơn thu hộ chỉ có số tiền.
function formatInvoiceBasis(inv) {
  if (inv.fee_type === "GUI_XE") return [`${formatArea(inv.area)} xe`, `${formatVnd(inv.unit_price)}/xe`];
  if (inv.fee_type === "THU_HO") return ["—", "—"];
  return [formatArea(inv.area), formatVnd(inv.unit_price)];
}

function getLocalTodayIso() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function getNextDayIso(dateStr) {
  const parts = String(dateStr || getLocalTodayIso()).slice(0, 10).split("-").map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) return getLocalTodayIso();
  const dt = new Date(parts[0], parts[1] - 1, parts[2] + 1);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

function getMonthBounds(monthStr) {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(String(monthStr || ""))) return null;
  const year = Number(monthStr.slice(0, 4));
  const month = Number(monthStr.slice(5, 7));
  const maxDay = new Date(year, month, 0).getDate();
  return {
    firstDay: `${monthStr}-01`,
    lastDay: `${monthStr}-${String(maxDay).padStart(2, "0")}`,
  };
}

function resolveFeePriceForMonth(fc, prices, monthStr) {
  const bounds = getMonthBounds(monthStr);
  if (!bounds) {
    return { eligible: false, reason: "Kỳ thu không hợp lệ." };
  }
  if (fc.status !== "ACTIVE") {
    return { eligible: false, reason: "Khoản thu đã ngừng hiệu lực." };
  }
  if (fc.start_date && fc.start_date > bounds.lastDay) {
    return {
      eligible: false,
      reason: `Chưa đến ngày hiệu lực (bắt đầu ${formatDate(fc.start_date)}).`,
    };
  }
  if (fc.end_date && fc.end_date < bounds.firstDay) {
    return {
      eligible: false,
      reason: `Đã hết hiệu lực (kết thúc ${formatDate(fc.end_date)}).`,
    };
  }
  const priceDate = fc.start_date && fc.start_date > bounds.firstDay ? fc.start_date : bounds.firstDay;
  const matched = (prices || []).find(
    (p) => p.start_date <= priceDate && (!p.end_date || p.end_date >= priceDate)
  );
  if (!matched) {
    return {
      eligible: false,
      reason: `Chưa có mốc đơn giá hiệu lực cho ngày ${formatDate(priceDate)}.`,
    };
  }
  return { eligible: true, priceDate, price: matched };
}

function renderPricePeriodStatusBadge(price, todayIso) {
  if (price.end_date && price.end_date < todayIso) {
    return `<span class="badge badge-neutral">Đã kết thúc</span>`;
  }
  if (price.start_date > todayIso) {
    return `<span class="badge badge-info">Đã lên lịch</span>`;
  }
  return `<span class="badge badge-success">Đang áp dụng</span>`;
}

export async function renderBillingView(container, { user }) {
  if (user.role === "CU_DAN") {
    await renderResidentBillingView(container, user);
    return;
  }

  const isAdmin = user.role === "ADMIN_BQT";
  const state = {
    tab: "quick_collect",
    qc: { keyword: "", page: 1 },
    inv: { keyword: "", from_month: "", to_month: "", status: "", page: 1 },
    pay: { keyword: "", status: "", method: "", page: 1 },
    selectedHousehold: null,
  };

  container.innerHTML = `
    <div class="tabs-bar" role="tablist">
      <button type="button" class="tab-btn active" data-btab="quick_collect">Thu phí nhanh (≤ 3 bước)</button>
      <button type="button" class="tab-btn" data-btab="invoices">Khoản phải thu &amp; Công nợ</button>
      <button type="button" class="tab-btn" data-btab="reconcile">Đối soát &amp; Lịch sử thu</button>
      <button type="button" class="tab-btn" data-btab="issue">Lập kỳ &amp; Tính phí tự động</button>
      <button type="button" class="tab-btn" data-btab="closing">Chốt sổ &amp; Nhắc nợ</button>
      <button type="button" class="tab-btn" data-btab="categories">Danh mục khoản thu</button>
      <button type="button" class="tab-btn" data-btab="services">Gửi xe &amp; Thu hộ (V2)</button>
    </div>
    <div id="billing-tab-content"></div>
  `;

  const tabBody = document.getElementById("billing-tab-content");
  const tabs = container.querySelectorAll("[data-btab]");
  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tab = btn.dataset.btab;
      tabs.forEach((b) => b.classList.toggle("active", b === btn));
      renderActiveTab();
    });
  });

  async function renderActiveTab() {
    if (state.tab === "quick_collect") await renderQuickCollectTab();
    else if (state.tab === "invoices") await renderInvoicesTab();
    else if (state.tab === "reconcile") await renderReconcileTab();
    else if (state.tab === "issue") await renderIssueBillingTab();
    else if (state.tab === "closing") await renderClosingTab();
    else if (state.tab === "categories") await renderCategoriesTab();
    else if (state.tab === "services") renderServiceFeesTab(tabBody, getLocalTodayIso().slice(0, 7));
  }

  // --- TAB 1: THU PHÍ NHANH (<= 3 BƯỚC CLICK - NFR-010, TÌM KIẾM SERVER-SIDE CHO 500-1000 HỘ - NFR-011) ---
  async function renderQuickCollectTab() {
    tabBody.innerHTML = `<div class="card"><div class="empty-state">Đang tải dữ liệu thu phí nhanh...</div></div>`;
    let feeRes;
    try {
      feeRes = await apiRequest("/api/fee-categories?status=ACTIVE");
    } catch (err) {
      if (err && err.status === 401) return;
      tabBody.innerHTML = `
        <div class="banner banner-danger" role="alert" data-error-type="${isNetworkError(err) ? "network" : "request"}">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
            <span>${escapeHtml(err?.message || "Không thể tải danh mục khoản thu.")}</span>
            <button type="button" class="btn btn-outline btn-sm" id="qc-init-retry-btn">Thử lại</button>
          </div>
        </div>
      `;
      const retryBtn = document.getElementById("qc-init-retry-btn");
      if (retryBtn) retryBtn.onclick = renderQuickCollectTab;
      return;
    }
    const voluntaryFunds = (feeRes.items || []).filter((f) => f.type === "TU_NGUYEN" && f.is_open);

    tabBody.innerHTML = `
      <div class="grid-2" style="grid-template-columns: 1fr 1.55fr;">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Bước 1: Chọn hộ gia đình nộp tiền</h3>
              <p class="card-subtitle">Tìm kiếm trực tiếp trên máy chủ theo mã căn, mã hộ hoặc tên chủ hộ (hỗ trợ 1.000+ hộ)</p>
            </div>
          </div>
          <div class="form-group" style="margin-bottom:10px;">
            <input type="text" id="qc-hh-filter" value="${escapeHtml(state.qc.keyword)}" placeholder="Tìm nhanh: 1201, H1202, Nguyễn Văn An..." />
          </div>
          <div id="qc-hh-list" style="display:flex;flex-direction:column;gap:6px;max-height:420px;overflow-y:auto;"></div>
          <div class="pagination" id="qc-hh-pagination" style="margin-top:10px;"></div>
        </div>

        <div class="card" id="qc-detail-panel">
          <div class="empty-state">Chọn một hộ gia đình ở cột bên trái để xem khoản nợ &amp; ghi nhận thu tiền.</div>
        </div>
      </div>
    `;

    const listEl = document.getElementById("qc-hh-list");
    const detailEl = document.getElementById("qc-detail-panel");
    const pagEl = document.getElementById("qc-hh-pagination");
    let hhListSeq = 0;
    let obligationSeq = 0;

    function syncSelectedHouseholdHighlight() {
      listEl.querySelectorAll("[data-qc-hh-id]").forEach((btn) => {
        const active = String(state.selectedHousehold?.id || "") === btn.dataset.qcHhId;
        btn.classList.toggle("btn-primary", active);
        btn.classList.toggle("btn-outline", !active);
      });
    }

    async function loadHouseholdList() {
      const seq = ++hhListSeq;
      listEl.innerHTML = `<div class="empty-state">Đang tải danh sách hộ...</div>`;
      let hhRes;
      try {
        hhRes = await apiRequest(
          `/api/households${buildQuery({ status: "ACTIVE", keyword: state.qc.keyword, page: state.qc.page, page_size: 20 })}`
        );
      } catch (err) {
        if (seq !== hhListSeq || (err && err.status === 401)) return;
        listEl.innerHTML = `
          <div class="banner banner-danger" role="alert">
            <div>${escapeHtml(err?.message || "Không thể tải danh sách hộ.")}</div>
            <button type="button" class="btn btn-outline btn-sm" style="margin-top:8px;" id="qc-hh-retry-btn">Thử lại</button>
          </div>
        `;
        const retryBtn = document.getElementById("qc-hh-retry-btn");
        if (retryBtn) retryBtn.onclick = loadHouseholdList;
        pagEl.innerHTML = "";
        return;
      }
      if (seq !== hhListSeq) return;
      const items = hhRes.items || [];
      if (!items.length) {
        listEl.innerHTML = `<div class="empty-state">Không tìm thấy hộ phù hợp.</div>`;
      } else {
        if (!state.selectedHousehold) {
          state.selectedHousehold = items[0];
          loadHouseholdObligations(state.selectedHousehold);
        }
        listEl.innerHTML = items
          .map(
            (h) => `
          <button type="button" class="btn ${state.selectedHousehold?.id === h.id ? "btn-primary" : "btn-outline"}"
            style="justify-content:space-between;width:100%;text-align:left;" data-qc-hh-id="${h.id}" data-qc-hh='${escapeHtml(JSON.stringify(h))}'>
            <span><strong>Căn ${escapeHtml(h.apartment_number)}</strong> (${escapeHtml(h.household_code)}) — ${escapeHtml(h.head_name || "Chủ hộ")}</span>
            <span class="muted" style="color:inherit;opacity:0.85;">${formatArea(h.area)} m²</span>
          </button>`
          )
          .join("");

        listEl.querySelectorAll("[data-qc-hh]").forEach((btn) => {
          btn.onclick = () => {
            state.selectedHousehold = JSON.parse(btn.dataset.qcHh);
            syncSelectedHouseholdHighlight();
            loadHouseholdObligations(state.selectedHousehold);
          };
        });
      }

      renderPagination(pagEl, {
        page: hhRes.page,
        pageSize: hhRes.page_size,
        total: hhRes.total,
        onPageChange: (p) => {
          state.qc.page = p;
          loadHouseholdList();
        },
      });
    }

    async function loadHouseholdObligations(hh) {
      if (!hh) return;
      const seq = ++obligationSeq;
      detailEl.innerHTML = `<div class="empty-state">Đang tải các khoản nợ của hộ ${escapeHtml(hh.household_code)}...</div>`;
      let invRes;
      try {
        invRes = await apiRequest(`/api/invoices?household_id=${hh.id}&status=OUTSTANDING&page_size=100`);
      } catch (err) {
        if (seq !== obligationSeq || (err && err.status === 401)) return;
        detailEl.innerHTML = `
          <div class="banner banner-danger" role="alert">
            <div>${escapeHtml(err?.message || "Không thể tải danh sách khoản phải thu của hộ.")}</div>
            <button type="button" class="btn btn-outline btn-sm" style="margin-top:8px;" id="qc-ob-retry-btn">Thử lại</button>
          </div>
        `;
        const retryBtn = document.getElementById("qc-ob-retry-btn");
        if (retryBtn) retryBtn.onclick = () => loadHouseholdObligations(hh);
        return;
      }
      if (seq !== obligationSeq) return;
      const unpaid = invRes.items || [];

      detailEl.innerHTML = `
        <div class="card-header">
          <div>
            <h3 class="card-title">Bước 2–3: Thu phí Hộ ${escapeHtml(hh.household_code)} (Căn ${escapeHtml(hh.apartment_number)})</h3>
            <p class="card-subtitle">Chủ hộ: ${escapeHtml(hh.head_name || "—")} • Diện tích: ${formatArea(hh.area)} m²</p>
          </div>
          <button type="button" class="btn btn-success btn-sm" id="qc-donate-btn">+ Ghi nhận Quỹ tự nguyện</button>
        </div>

        <h4 style="margin:0 0 8px;">Khoản phí bắt buộc chưa đóng đủ (${unpaid.length})</h4>
        <div class="table-wrap" style="margin-bottom:14px;">
          <table>
            <thead>
              <tr>
                <th>Kỳ</th>
                <th>Khoản thu</th>
                <th class="num">Phải thu (đ)</th>
                <th class="num">Đã nộp (đ)</th>
                <th class="num">Còn nợ (đ)</th>
                <th>Hạn nộp</th>
                <th style="text-align:right;">Thu nhanh</th>
              </tr>
            </thead>
            <tbody>
              ${
                unpaid.length
                  ? unpaid
                      .map(
                        (inv) => `
                  <tr>
                    <td class="mono">${formatBillingMonth(inv.billing_month)}</td>
                    <td class="fw-600">${escapeHtml(inv.fee_name)}</td>
                    <td class="num">${formatVnd(inv.amount)}</td>
                    <td class="num">${formatVnd(inv.paid_amount)}</td>
                    <td class="num text-danger fw-700">${formatVnd(inv.remaining_amount)}</td>
                    <td>${formatDate(inv.due_date)} ${inv.is_overdue ? `<span class="badge badge-danger">Quá hạn</span>` : ""}</td>
                    <td style="text-align:right;">
                      <button type="button" class="btn btn-primary btn-sm" data-pay-inv='${escapeHtml(JSON.stringify(inv))}'>Thu tiền</button>
                    </td>
                  </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="7" class="empty-state text-success">Hộ gia đình đã hoàn thành 100% các khoản phí bắt buộc.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      `;

      detailEl.querySelectorAll("[data-pay-inv]").forEach((btn) => {
        btn.onclick = () => openQuickPayModal(hh, JSON.parse(btn.dataset.payInv), null, () => loadHouseholdObligations(hh));
      });
      document.getElementById("qc-donate-btn").onclick = () => {
        if (!voluntaryFunds.length) {
          showToast("Hiện không có quỹ tự nguyện nào đang mở.", "warning");
          return;
        }
        openQuickPayModal(hh, null, voluntaryFunds, () => loadHouseholdObligations(hh));
      };
    }

    document.getElementById("qc-hh-filter").addEventListener(
      "input",
      debounce((e) => {
        state.qc.keyword = e.target.value;
        state.qc.page = 1;
        loadHouseholdList();
      }, 220)
    );
    await loadHouseholdList();
    if (state.selectedHousehold) {
      await loadHouseholdObligations(state.selectedHousehold);
    }
  }

  function openQuickPayModal(hh, invoice, voluntaryFunds, onSuccess) {
    const isVoluntary = !invoice;
    const dialog = openModal({
      title: isVoluntary
        ? `Ghi nhận đóng góp tự nguyện — Hộ ${hh.household_code}`
        : `Thu phí ${invoice.fee_name} (${formatBillingMonth(invoice.billing_month)})`,
      bodyHtml: `
        <form id="quick-pay-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="banner banner-info">
            Hộ: <strong>${escapeHtml(hh.household_code)}</strong> (Căn ${escapeHtml(hh.apartment_number)}) — Chủ hộ: <strong>${escapeHtml(hh.head_name || "—")}</strong>
            ${invoice ? `<div>Dư nợ hiện tại: <strong class="text-danger" id="qp-remaining">${formatVnd(invoice.remaining_amount)} đ</strong></div>` : ""}
          </div>
          ${
            isVoluntary
              ? `<div class="form-group">
                  <label>Chọn Quỹ vận động tự nguyện <span class="req">*</span></label>
                  <select name="fee_category_id">
                    ${voluntaryFunds.map((f) => `<option value="${f.id}">${escapeHtml(f.name)}</option>`).join("")}
                  </select>
                </div>`
              : ""
          }
          <div class="form-grid-2">
            <div class="form-group">
              <label>Số tiền thực nhận (VNĐ) <span class="req">*</span></label>
              <input name="amount" type="number" step="100" min="1" value="${invoice ? escapeHtml(invoice.remaining_amount) : "200000"}" required />
              <span class="field-error" data-error-for="amount"></span>
            </div>
            <div class="form-group">
              <label>Phương thức thanh toán <span class="req">*</span></label>
              <select name="method" id="qp-method">
                <option value="CASH">Tiền mặt tại quầy</option>
                <option value="BANK_TRANSFER">Chuyển khoản (đã đối soát)</option>
              </select>
            </div>
          </div>
          <div class="form-group" id="qp-ref-group" hidden>
            <label>Mã tham chiếu giao dịch ngân hàng <span class="req">*</span></label>
            <input name="reference_code" type="text" placeholder="Ví dụ: FT2633012345" />
            <span class="field-error" data-error-for="reference_code"></span>
          </div>
        </form>
      `,
      footerHtml: `
        <div class="toast payment-pending-toast" id="qp-pending" role="status" hidden>
          <span class="payment-pending-spinner" aria-hidden="true"></span>
          <div><strong>Đang xử lý khoản thu</strong><br />Vui lòng chờ trong giây lát.</div>
        </div>
        <button type="button" class="btn btn-outline" id="qp-cancel-btn">Hủy</button>
        <button type="submit" form="quick-pay-form" class="btn btn-success" id="qp-submit-btn">Xác nhận đã thu &amp; In biên lai</button>
      `,
    });

    document.getElementById("qp-cancel-btn").onclick = closeModal;
    const methodSel = document.getElementById("qp-method");
    const refGroup = document.getElementById("qp-ref-group");
    methodSel.onchange = () => {
      refGroup.hidden = methodSel.value !== "BANK_TRANSFER";
    };

    const form = document.getElementById("quick-pay-form");
    const submitBtn = document.getElementById("qp-submit-btn");
    const pendingToast = document.getElementById("qp-pending");
    const remaining = form.querySelector("#qp-remaining");
    let isSubmitting = false;

    form.onsubmit = async (e) => {
      e.preventDefault();
      if (isSubmitting || submitBtn.disabled) return;
      clearFormErrors(form);
      isSubmitting = true;
      submitBtn.disabled = true;
      submitBtn.textContent = "Đang xử lý...";
      pendingToast.hidden = false;
      let res;
      let paidInFull = false;
      try {
        res = await apiRequest("/api/payments/record", {
          method: "POST",
          body: {
            household_id: hh.id,
            invoice_id: invoice ? invoice.id : null,
            fee_category_id: invoice ? invoice.fee_category_id : form.fee_category_id.value,
            amount: form.amount.value,
            method: form.method.value,
            reference_code: form.method.value === "BANK_TRANSFER" ? form.reference_code.value : null,
          },
        });
      } catch (err) {
        if (err && err.status === 401) return;
        if (remaining && err.details?.remaining_amount != null) {
          remaining.textContent = `${formatVnd(err.details.remaining_amount)} đ`;
          paidInFull = Number(err.details.remaining_amount) === 0;
        }
        if (err && err.status === 409) {
          showFormError(form, err.message, err.field);
          if (paidInFull) {
            onSuccess().catch(() => {});
          }
        } else {
          showFormError(form, err.message, err.field);
        }
        return;
      } finally {
        isSubmitting = false;
        pendingToast.hidden = true;
        submitBtn.disabled = paidInFull;
        submitBtn.textContent = paidInFull ? "Hóa đơn đã thanh toán đủ" : "Xác nhận đã thu & In biên lai";
      }
      if (!form.isConnected || !dialog.open) return;
      closeModal();
      showToast(res.message, "success");
      if (res.payment && res.payment.status === "CONFIRMED") {
        renderReceiptModal(res.payment);
      }
      await onSuccess().catch((err) => {
        if (err && err.status === 401) return;
        showToast(err.message, "error");
      });
    };
  }

  // --- TAB 2: KHOẢN PHẢI THU & CÔNG NỢ ---
  async function renderInvoicesTab() {
    tabBody.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:220px;">
              <label>Tìm hộ / căn hộ / khoản thu</label>
              <input type="text" id="inv-search" value="${escapeHtml(state.inv.keyword)}" placeholder="1201, H1201, Phí quản lý..." />
            </div>
            <div class="form-group">
              <label>Từ kỳ (Tháng)</label>
              <input type="month" id="inv-from-month" value="${escapeHtml(state.inv.from_month)}" />
            </div>
            <div class="form-group">
              <label>Đến kỳ (Tháng)</label>
              <input type="month" id="inv-to-month" value="${escapeHtml(state.inv.to_month)}" />
            </div>
            <div class="form-group">
              <label>Trạng thái</label>
              <select id="inv-status">
                <option value="">Tất cả</option>
                <option value="OUTSTANDING" ${state.inv.status === "OUTSTANDING" ? "selected" : ""}>Còn nợ (Chưa / Thiếu)</option>
                <option value="PAID" ${state.inv.status === "PAID" ? "selected" : ""}>Đã đóng đủ</option>
                <option value="PARTIAL" ${state.inv.status === "PARTIAL" ? "selected" : ""}>Đóng một phần</option>
                <option value="UNPAID" ${state.inv.status === "UNPAID" ? "selected" : ""}>Chưa đóng</option>
              </select>
            </div>
          </div>
          <div id="inv-summary-badges" class="toolbar-actions"></div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Kỳ</th>
                <th>Hộ / Căn hộ</th>
                <th>Khoản thu</th>
                <th class="num">DT (m²)</th>
                <th class="num">Đơn giá (đ/m²)</th>
                <th class="num">Phí kỳ này (đ)</th>
                <th class="num">Nợ trước (đ)</th>
                <th class="num">Đã nộp (đ)</th>
                <th class="num">Còn nợ kỳ (đ)</th>
                <th>Hạn nộp</th>
                <th>Trạng thái</th>
              </tr>
            </thead>
            <tbody id="inv-tbody"></tbody>
          </table>
        </div>
        <div class="pagination" id="inv-pagination"></div>
      </div>
    `;

    async function loadInvoices() {
      const res = await apiRequest(`/api/invoices${buildQuery({ ...state.inv, page_size: 15 })}`);
      document.getElementById("inv-summary-badges").innerHTML = `
        <span class="badge badge-info">Phải thu: ${formatVnd(res.summary.total_amount)} đ</span>
        <span class="badge badge-success">Đã thu: ${formatVnd(res.summary.total_paid)} đ</span>
        <span class="badge badge-danger">Còn nợ: ${formatVnd(res.summary.total_remaining)} đ</span>
      `;
      const tbody = document.getElementById("inv-tbody");
      tbody.innerHTML = res.items.length
        ? res.items
            .map(
              (i) => `
          <tr>
            <td class="mono">${formatBillingMonth(i.billing_month)}</td>
            <td><strong>${escapeHtml(i.household_code)}</strong> (Căn ${escapeHtml(i.apartment_number)})</td>
            <td>${escapeHtml(i.fee_name)}</td>
            ${formatInvoiceBasis(i).map((text) => `<td class="num">${text}</td>`).join("")}
            <td class="num">${formatVnd(i.amount)}</td>
            <td class="num">${formatVnd(i.previous_debt)}</td>
            <td class="num text-success">${formatVnd(i.paid_amount)}</td>
            <td class="num fw-700 ${Number(i.remaining_amount) > 0 ? "text-danger" : ""}">${formatVnd(i.remaining_amount)}</td>
            <td>${formatDate(i.due_date)} ${i.is_overdue ? `<span class="badge badge-danger">Quá hạn</span>` : ""}</td>
            <td>${renderBadge(i.status)}</td>
          </tr>`
            )
            .join("")
        : `<tr><td colspan="11" class="empty-state">Không có khoản phải thu phù hợp.</td></tr>`;

      renderPagination(document.getElementById("inv-pagination"), {
        page: res.page,
        pageSize: res.page_size,
        total: res.total,
        onPageChange: (p) => {
          state.inv.page = p;
          loadInvoices();
        },
      });
    }

    document.getElementById("inv-search").addEventListener(
      "input",
      debounce((e) => {
        state.inv.keyword = e.target.value;
        state.inv.page = 1;
        loadInvoices();
      })
    );
    document.getElementById("inv-from-month").addEventListener("change", (e) => {
      state.inv.from_month = e.target.value;
      state.inv.page = 1;
      loadInvoices();
    });
    document.getElementById("inv-to-month").addEventListener("change", (e) => {
      state.inv.to_month = e.target.value;
      state.inv.page = 1;
      loadInvoices();
    });
    document.getElementById("inv-status").addEventListener("change", (e) => {
      state.inv.status = e.target.value;
      state.inv.page = 1;
      loadInvoices();
    });

    await loadInvoices();
  }

  // --- TAB 3: ĐỐI SOÁT CHUYỂN KHOẢN & LỊCH SỬ THU ---
  async function renderReconcileTab() {
    tabBody.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:220px;">
              <label>Tìm mã biên lai / mã tham chiếu / hộ</label>
              <input type="text" id="pay-search" value="${escapeHtml(state.pay.keyword)}" placeholder="CK-, BL-, FT..." />
            </div>
            <div class="form-group">
              <label>Trạng thái đối soát</label>
              <select id="pay-status">
                <option value="">Tất cả</option>
                <option value="PENDING_RECONCILIATION" ${state.pay.status === "PENDING_RECONCILIATION" ? "selected" : ""}>Chờ đối soát</option>
                <option value="CONFIRMED" ${state.pay.status === "CONFIRMED" ? "selected" : ""}>Đã xác nhận</option>
                <option value="REJECTED" ${state.pay.status === "REJECTED" ? "selected" : ""}>Đã từ chối</option>
              </select>
            </div>
            <div class="form-group">
              <label>Phương thức</label>
              <select id="pay-method">
                <option value="">Tất cả</option>
                <option value="CASH" ${state.pay.method === "CASH" ? "selected" : ""}>Tiền mặt</option>
                <option value="BANK_TRANSFER" ${state.pay.method === "BANK_TRANSFER" ? "selected" : ""}>Chuyển khoản</option>
              </select>
            </div>
          </div>
          <div id="pay-pending-badge"></div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Mã biên lai</th>
                <th>Hộ / Căn hộ</th>
                <th>Khoản thu / Quỹ</th>
                <th>Phương thức &amp; Tham chiếu</th>
                <th class="num">Số tiền (đ)</th>
                <th>Thời gian</th>
                <th>Trạng thái</th>
                <th style="text-align:right;">Thao tác</th>
              </tr>
            </thead>
            <tbody id="pay-tbody"></tbody>
          </table>
        </div>
        <div class="pagination" id="pay-pagination"></div>
      </div>
    `;

    async function loadPayments() {
      const pendingBadge = tabBody.querySelector("#pay-pending-badge");
      const tbody = tabBody.querySelector("#pay-tbody");
      if (!pendingBadge || !tbody) return;
      const res = await apiRequest(`/api/payments${buildQuery({ ...state.pay, page_size: 15 })}`);
      if (!tbody.isConnected) return;
      pendingBadge.innerHTML =
        res.pending_reconciliation_count > 0
          ? `<span class="badge badge-warning">Có ${res.pending_reconciliation_count} giao dịch chờ đối soát</span>`
          : `<span class="badge badge-success">Không còn giao dịch tồn đọng</span>`;

      tbody.innerHTML = res.items.length
        ? res.items
            .map(
              (p) => `
          <tr>
            <td class="mono fw-700">${escapeHtml(p.receipt_code)}</td>
            <td>${escapeHtml(p.household_code)} (Căn ${escapeHtml(p.apartment_number)})</td>
            <td>${escapeHtml(p.fee_name)} ${p.billing_month ? `<span class="muted">(${escapeHtml(p.billing_month)})</span>` : ""}</td>
            <td>${renderBadge(p.method)} ${p.reference_code ? `<div class="mono muted" style="font-size:12px;">${escapeHtml(p.reference_code)}</div>` : ""}</td>
            <td class="num fw-700">${formatVnd(p.amount)}</td>
            <td>${formatDateTime(p.paid_at)}</td>
            <td>${renderBadge(p.status)}</td>
            <td>
              <div class="row-actions" data-payment-actions="${p.id}">
                ${
                  p.status === "PENDING_RECONCILIATION"
                    ? `<button type="button" class="btn btn-success btn-sm" data-rec-ok="${p.id}">Xác nhận đã nhận</button>
                       <button type="button" class="btn btn-danger btn-sm" data-rec-no="${p.id}">Từ chối</button>`
                    : p.status === "CONFIRMED"
                      ? `<button type="button" class="btn btn-outline btn-sm" data-rec-view="${p.id}">Biên lai</button>`
                      : `<span class="muted" style="font-size:12.5px;" data-receipt-status="rejected">Không cấp biên lai</span>`
                }
              </div>
            </td>
          </tr>`
            )
            .join("")
        : `<tr><td colspan="8" class="empty-state">Không có giao dịch phù hợp.</td></tr>`;

      tbody.querySelectorAll("[data-rec-ok]").forEach((btn) => {
        btn.onclick = async () => {
          if (btn.disabled) return;
          const ok = await openConfirm({
            title: "Xác nhận đối soát chuyển khoản",
            message: "Xác nhận tiền chuyển khoản đã vào tài khoản chung cư và khấu trừ công nợ cho hộ gia đình?",
          });
          if (!ok) return;
          const rowActions = btn.closest("[data-payment-actions]");
          const siblingBtns = rowActions ? Array.from(rowActions.querySelectorAll("button")) : [btn];
          siblingBtns.forEach((b) => (b.disabled = true));
          const origText = btn.textContent;
          btn.textContent = "Đang xác nhận...";
          try {
            const out = await apiRequest(`/api/payments/${btn.dataset.recOk}/reconcile`, {
              method: "POST",
              body: { approve: true, note: "Đã đối soát sao kê ngân hàng" },
            });
            showToast(out.message, "success");
            loadPayments();
          } catch (err) {
            if (err && err.status === 401) return;
            showToast(err.message, "error");
            if (err && err.status === 409) {
              loadPayments();
            } else {
              siblingBtns.forEach((b) => (b.disabled = false));
              btn.textContent = origText;
            }
          }
        };
      });
      tbody.querySelectorAll("[data-rec-no]").forEach((btn) => {
        btn.onclick = () => openRejectTransferModal(Number(btn.dataset.recNo), loadPayments);
      });
      tbody.querySelectorAll("[data-rec-view]").forEach((btn) => {
        btn.onclick = async () => {
          if (btn.disabled) return;
          btn.disabled = true;
          try {
            const out = await apiRequest(`/api/payments/${btn.dataset.recView}/receipt`);
            renderReceiptModal(out.payment);
          } catch (err) {
            if (err && err.status === 401) return;
            showToast(err?.message || "Không thể tải biên lai giao dịch.", "error");
          } finally {
            btn.disabled = false;
          }
        };
      });

      renderPagination(document.getElementById("pay-pagination"), {
        page: res.page,
        pageSize: res.page_size,
        total: res.total,
        onPageChange: (p) => {
          state.pay.page = p;
          loadPayments();
        },
      });
    }

    document.getElementById("pay-search").addEventListener(
      "input",
      debounce((e) => {
        state.pay.keyword = e.target.value;
        state.pay.page = 1;
        loadPayments();
      })
    );
    document.getElementById("pay-status").addEventListener("change", (e) => {
      state.pay.status = e.target.value;
      state.pay.page = 1;
      loadPayments();
    });
    document.getElementById("pay-method").addEventListener("change", (e) => {
      state.pay.method = e.target.value;
      state.pay.page = 1;
      loadPayments();
    });

    await loadPayments();
  }

  function openRejectTransferModal(paymentId, onDone) {
    openModal({
      title: "Từ chối giao dịch chuyển khoản",
      bodyHtml: `
        <form id="rej-tr-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Lý do từ chối đối soát <span class="req">*</span></label>
            <textarea name="note" rows="3" placeholder="Ví dụ: Không tìm thấy giao dịch trên sao kê ngân hàng hoặc sai mã tham chiếu..." required></textarea>
            <span class="field-error" data-error-for="note"></span>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="rej-tr-cancel">Hủy</button>
        <button type="submit" form="rej-tr-form" class="btn btn-danger" id="rej-tr-submit">Xác nhận từ chối</button>
      `,
    });
    document.getElementById("rej-tr-cancel").onclick = closeModal;
    const form = document.getElementById("rej-tr-form");
    const submitBtn = document.getElementById("rej-tr-submit");
    let isSubmitting = false;
    form.onsubmit = async (e) => {
      e.preventDefault();
      if (isSubmitting || submitBtn.disabled) return;
      clearFormErrors(form);
      isSubmitting = true;
      submitBtn.disabled = true;
      submitBtn.textContent = "Đang xử lý...";
      let conflictFinalized = false;
      try {
        const res = await apiRequest(`/api/payments/${paymentId}/reconcile`, {
          method: "POST",
          body: { approve: false, note: form.note.value },
        });
        closeModal();
        showToast(res.message, "info");
        onDone();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
        if (err && err.status === 409) {
          conflictFinalized = true;
          onDone();
        }
      } finally {
        isSubmitting = false;
        if (submitBtn && submitBtn.isConnected) {
          submitBtn.disabled = conflictFinalized;
          submitBtn.textContent = conflictFinalized ? "Giao dịch đã được xử lý" : "Xác nhận từ chối";
        }
      }
    };
  }

  // --- TAB 4: LẬP KỲ & TÍNH PHÍ TỰ ĐỘNG (UC011) ---
  async function renderIssueBillingTab() {
    tabBody.innerHTML = `<div class="card"><div class="empty-state">Đang tải danh mục khoản thu và mốc giá...</div></div>`;
    let allMandatoryFees = [];
    const priceMap = new Map();
    try {
      const feeRes = await apiRequest("/api/fee-categories?type=BAT_BUOC_DIEN_TICH");
      allMandatoryFees = feeRes.items || [];
      await Promise.all(
        allMandatoryFees.map(async (f) => {
          try {
            const pr = await apiRequest(`/api/fee-categories/${f.id}/prices`);
            priceMap.set(f.id, pr.items || []);
          } catch (err) {
            if (err && err.status === 401) throw err;
            priceMap.set(f.id, []);
          }
        })
      );
    } catch (err) {
      if (err && err.status === 401) return;
      tabBody.innerHTML = `
        <div class="banner banner-danger" role="alert" data-error-type="${isNetworkError(err) ? "network" : "request"}">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
            <span>${escapeHtml(err?.message || "Không thể tải danh mục khoản thu bắt buộc.")}</span>
            <button type="button" class="btn btn-outline btn-sm" id="iss-init-retry-btn">Thử lại</button>
          </div>
        </div>
      `;
      const retryBtn = document.getElementById("iss-init-retry-btn");
      if (retryBtn) retryBtn.onclick = renderIssueBillingTab;
      return;
    }

    const activeFees = allMandatoryFees.filter((f) => f.status === "ACTIVE");
    const defaultMonth = getLocalTodayIso().slice(0, 7);
    tabBody.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Lập kỳ &amp; Tính phí tự động toàn tòa nhà (UC011)</h3>
            <p class="card-subtitle">Công thức: Phí kỳ này = Diện tích (m²) × Đơn giá hiệu lực (VNĐ/m²). Giá đổi giữa tháng áp dụng từ kỳ kế tiếp; hóa đơn đã lập giữ nguyên snapshot.</p>
          </div>
        </div>
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group">
              <label for="iss-month">Tháng lập kỳ <span class="req">*</span></label>
              <input type="month" id="iss-month" value="${defaultMonth}" />
            </div>
            <div class="form-group" style="min-width:260px;">
              <label for="iss-fee">Khoản thu bắt buộc áp dụng</label>
              <select id="iss-fee">
                <option value="ALL">Tất cả khoản phí bắt buộc hiệu lực trong kỳ</option>
                ${activeFees.map((f) => `<option value="${f.id}">${escapeHtml(f.name)}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-outline" id="iss-preview-btn">Tính thử &amp; Xem trước</button>
            <button type="button" class="btn btn-primary" id="iss-confirm-btn" disabled>Phát hành hóa đơn &amp; Gửi thông báo</button>
          </div>
        </div>
        <div id="iss-result-banner" class="banner banner-success" style="margin-bottom:12px;" hidden></div>
        <div id="iss-eligibility-box" style="margin-bottom:14px;"></div>
        <div id="iss-preview-area">
          <div class="banner banner-info">Chọn kỳ tháng và nhấn <strong>Tính thử &amp; Xem trước</strong> để kiểm tra bảng tính phí trước khi phát hành.</div>
        </div>
      </div>
    `;

    const previewBtn = document.getElementById("iss-preview-btn");
    const confirmBtn = document.getElementById("iss-confirm-btn");
    const resultBannerEl = document.getElementById("iss-result-banner");
    const eligibilityEl = document.getElementById("iss-eligibility-box");
    const areaEl = document.getElementById("iss-preview-area");
    const monthInput = document.getElementById("iss-month");
    const feeSelect = document.getElementById("iss-fee");
    let latestPreview = null;

    function renderEligibilityBox() {
      const month = monthInput.value;
      const periodText = formatBillingMonth(month);
      const included = [];
      const excluded = [];
      allMandatoryFees.forEach((fc) => {
        const evalRes = resolveFeePriceForMonth(fc, priceMap.get(fc.id) || [], month);
        if (evalRes.eligible) included.push({ fc, ...evalRes });
        else excluded.push({ fc, ...evalRes });
      });

      const includedHtml = included.length
        ? `<div class="table-wrap" style="margin-bottom:10px;">
            <table id="iss-included-fees-table">
              <thead>
                <tr>
                  <th>Khoản thu áp dụng kỳ ${escapeHtml(periodText)}</th>
                  <th class="num">Đơn giá hiệu lực (đ/m²)</th>
                  <th>Mốc giá áp dụng</th>
                  <th>Hiệu lực khoản thu</th>
                  <th class="num">HĐ đã lập (tất cả kỳ)</th>
                </tr>
              </thead>
              <tbody>
                ${included
                  .map(
                    ({ fc, price, priceDate }) => `<tr>
                      <td class="fw-600">${escapeHtml(fc.name)}</td>
                      <td class="num text-success fw-700">${formatVnd(price.unit_price)}</td>
                      <td>${formatDate(price.start_date)} ${price.end_date ? `→ ${formatDate(price.end_date)}` : "→ Không thời hạn"} <span class="muted">(lấy tại ${formatDate(priceDate)})</span></td>
                      <td>${formatDate(fc.start_date)} ${fc.end_date ? `→ ${formatDate(fc.end_date)}` : "→ Không thời hạn"}</td>
                      <td class="num">${fc.invoice_count ?? 0}</td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>`
        : `<div class="banner banner-warning" style="margin-bottom:10px;">Không có khoản phí bắt buộc nào có đơn giá hiệu lực cho kỳ <strong>${escapeHtml(periodText)}</strong>.</div>`;

      const excludedHtml = excluded.length
        ? `<div class="banner banner-warning" id="iss-excluded-fees-box">
            <strong>Khoản thu bị loại khỏi kỳ ${escapeHtml(periodText)} (${excluded.length}):</strong>
            <ul style="margin:6px 0 0 18px;padding:0;">
              ${excluded
                .map(
                  ({ fc, reason }) =>
                    `<li><strong>${escapeHtml(fc.name)}</strong>: ${escapeHtml(reason)}</li>`
                )
                .join("")}
            </ul>
          </div>`
        : `<div class="muted" style="font-size:12.5px;">Tất cả khoản phí bắt buộc đều nằm trong thời gian hiệu lực của kỳ ${escapeHtml(periodText)}.</div>`;

      eligibilityEl.innerHTML = includedHtml + excludedHtml;
    }

    const clearPreview = () => {
      latestPreview = null;
      confirmBtn.disabled = true;
      resultBannerEl.hidden = true;
      renderEligibilityBox();
      areaEl.innerHTML = `<div class="banner banner-info">Kỳ hoặc khoản thu đã thay đổi. Vui lòng nhấn <strong>Tính thử &amp; Xem trước</strong> trước khi phát hành.</div>`;
    };
    monthInput.addEventListener("input", clearPreview);
    monthInput.addEventListener("change", clearPreview);
    feeSelect.addEventListener("change", () => {
      latestPreview = null;
      confirmBtn.disabled = true;
      resultBannerEl.hidden = true;
      areaEl.innerHTML = `<div class="banner banner-info">Khoản thu đã thay đổi. Vui lòng nhấn <strong>Tính thử &amp; Xem trước</strong> trước khi phát hành.</div>`;
    });
    renderEligibilityBox();

    previewBtn.onclick = async () => {
      const request = { billing_month: monthInput.value, fee_category_id: feeSelect.value };
      latestPreview = request;
      confirmBtn.disabled = true;
      areaEl.innerHTML = `<div class="empty-state">Đang tính thử phí cho kỳ ${escapeHtml(formatBillingMonth(request.billing_month))}...</div>`;
      try {
        const res = await apiRequest("/api/billing/preview", {
          method: "POST",
          body: request,
        });
        if (latestPreview !== request) return;
        confirmBtn.disabled = res.count === 0;
        const alreadyIssuedFull = res.count === 0 && res.skipped_existing > 0;
        const appliedPricesMap = new Map();
        (res.items || []).forEach((it) => {
          if (!appliedPricesMap.has(it.fee_category_id)) {
            appliedPricesMap.set(it.fee_category_id, `${it.fee_name}: ${formatVnd(it.unit_price)} đ/m²`);
          }
        });
        const appliedSummary = appliedPricesMap.size
          ? `<div style="margin-top:4px;font-size:12.5px;">Đơn giá hiệu lực áp dụng: <strong>${Array.from(appliedPricesMap.values()).map(escapeHtml).join(" • ")}</strong></div>`
          : "";
        areaEl.innerHTML = `
          <div class="banner ${res.count > 0 ? "banner-success" : "banner-warning"}" id="iss-preview-banner" style="margin-bottom:12px;">
            ${
              alreadyIssuedFull
                ? `Kỳ <strong>${escapeHtml(formatBillingMonth(res.billing_month))}</strong> đã được phát hành đầy đủ cho các hộ hoạt động (bỏ qua <strong>${res.skipped_existing}</strong> hóa đơn đã lập — không sinh trùng).`
                : `Kỳ <strong>${escapeHtml(formatBillingMonth(res.billing_month))}</strong>: Sẽ phát hành <strong>${res.count}</strong> hóa đơn mới
                   (Bỏ qua <strong>${res.skipped_existing}</strong> hóa đơn đã lập).
                   • Tổng phí kỳ mới: <strong>${formatVnd(res.total_current)} đ</strong>
                   • Tổng nợ kỳ trước: <strong class="text-danger">${formatVnd(res.total_previous_debt)} đ</strong>`
            }
            ${appliedSummary}
          </div>
          ${
            res.items.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Hộ / Căn hộ</th>
                        <th>Khoản thu</th>
                        <th class="num">Diện tích (m²)</th>
                        <th class="num">Đơn giá (đ/m²)</th>
                        <th class="num">Phí kỳ này (đ)</th>
                        <th class="num">Nợ trước (đ)</th>
                        <th class="num">Tổng cần thu (đ)</th>
                        <th>Hạn nộp</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${res.items
                        .map(
                          (it) => `<tr>
                            <td><strong>${escapeHtml(it.household_code)}</strong> (Căn ${escapeHtml(it.apartment_number)})</td>
                            <td>${escapeHtml(it.fee_name)}</td>
                            <td class="num">${formatArea(it.area)}</td>
                            <td class="num">${formatVnd(it.unit_price)}</td>
                            <td class="num fw-600">${formatVnd(it.amount)}</td>
                            <td class="num text-danger">${formatVnd(it.previous_debt)}</td>
                            <td class="num fw-700">${formatVnd(it.total_payable)}</td>
                            <td>${formatDate(it.due_date)}</td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : ""
          }
        `;
      } catch (err) {
        if (latestPreview !== request) return;
        if (err && err.status === 401) return;
        areaEl.innerHTML = `<div class="banner banner-danger" id="iss-preview-error" role="alert">${escapeHtml(err.message)}</div>`;
      }
    };

    confirmBtn.onclick = async () => {
      const request = latestPreview;
      if (!request || confirmBtn.disabled) return;
      const ok = await openConfirm({
        title: "Xác nhận phát hành kỳ thu phí",
        message: `Phát hành toàn bộ hóa đơn xem trước cho kỳ <strong>${escapeHtml(formatBillingMonth(request.billing_month))}</strong> và gửi thông báo tự động tới cư dân?`,
      });
      if (!ok || latestPreview !== request) return;
      confirmBtn.disabled = true;
      try {
        const res = await apiRequest("/api/billing/issue", {
          method: "POST",
          body: request,
        });
        showToast(res.message, "success");
        resultBannerEl.innerHTML = `<strong>Kết quả phát hành kỳ ${escapeHtml(formatBillingMonth(res.billing_month))}:</strong> Đã phát hành <strong>${res.issued_count}</strong> hóa đơn • Tổng phí kỳ mới: <strong>${formatVnd(res.total_current)} đ</strong> • Nợ kỳ trước tham chiếu: <strong>${formatVnd(res.total_previous_debt)} đ</strong>.`;
        resultBannerEl.hidden = false;
        try {
          const refreshed = await apiRequest("/api/fee-categories?type=BAT_BUOC_DIEN_TICH");
          allMandatoryFees = refreshed.items || allMandatoryFees;
          renderEligibilityBox();
        } catch {
          // keep existing summary
        }
        await previewBtn.onclick();
      } catch (err) {
        if (err && err.status === 401) return;
        confirmBtn.disabled = false;
        showToast(err.message, "error");
      }
    };
  }

  // --- TAB 5: CHỐT SỔ CÔNG NỢ & NHẮC NỢ (UC015) ---
  async function renderClosingTab() {
    tabBody.innerHTML = `<div class="card"><div class="empty-state">Đang tải lịch sử chốt sổ công nợ...</div></div>`;
    let closingsRes;
    try {
      closingsRes = await apiRequest("/api/debt-closings");
    } catch (err) {
      if (err && err.status === 401) return;
      tabBody.innerHTML = `
        <div class="banner banner-danger" role="alert" data-error-type="${isNetworkError(err) ? "network" : "request"}">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
            <span>${escapeHtml(err?.message || "Không thể tải dữ liệu chốt sổ công nợ.")}</span>
            <button type="button" class="btn btn-outline btn-sm" id="cls-init-retry-btn">Thử lại</button>
          </div>
        </div>
      `;
      const retryBtn = document.getElementById("cls-init-retry-btn");
      if (retryBtn) retryBtn.onclick = renderClosingTab;
      return;
    }

    const closingByMonth = new Map((closingsRes.items || []).map((c) => [c.billing_month, c]));
    const defaultMonth = "2026-11";
    tabBody.innerHTML = `
      <div class="grid-2" style="grid-template-columns: 1.3fr 1fr;">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Chốt sổ công nợ cuối kỳ &amp; Gửi nhắc nợ</h3>
              <p class="card-subtitle">Tổng hợp số phải thu, thực thu, còn nợ bắt buộc (không tính quỹ tự nguyện). Tách rõ số liệu tại lúc chốt và công nợ hiện hành.</p>
            </div>
          </div>
          <div class="toolbar">
            <div class="toolbar-filters">
              <div class="form-group">
                <label for="cls-month">Chọn kỳ chốt sổ</label>
                <input type="month" id="cls-month" value="${defaultMonth}" />
              </div>
            </div>
            <div class="toolbar-actions">
              <button type="button" class="btn btn-outline" id="cls-preview-btn">Kiểm tra số liệu</button>
              <button type="button" class="btn btn-outline" id="cls-export-btn">Xuất CSV nợ hiện hành</button>
              <button type="button" class="btn btn-outline" id="cls-print-btn">In báo cáo chốt kỳ</button>
              <button type="button" class="btn btn-warning" id="cls-confirm-btn" disabled>Chốt sổ &amp; Gửi nhắc nợ</button>
            </div>
          </div>
          <div id="cls-preview-box"></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Lịch sử các kỳ đã chốt sổ</h3>
              <p class="card-subtitle">Tổng số tại thời điểm chốt của từng tháng (bảo toàn lịch sử)</p>
            </div>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Kỳ</th><th class="num">Phải thu (đ)</th><th class="num">Đã thu (đ)</th><th class="num">Còn nợ (đ)</th><th>Người chốt</th></tr></thead>
              <tbody>
                ${
                  closingsRes.items.length
                    ? closingsRes.items
                        .map(
                          (c) => `<tr>
                            <td class="mono fw-700">${formatBillingMonth(c.billing_month)}</td>
                            <td class="num">${formatVnd(c.total_receivable)}</td>
                            <td class="num text-success">${formatVnd(c.total_collected)}</td>
                            <td class="num text-danger">${formatVnd(c.total_remaining)}</td>
                            <td>${escapeHtml(c.closed_by_name || "—")}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="5" class="empty-state">Chưa có kỳ nào được chốt sổ.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    const previewBox = document.getElementById("cls-preview-box");
    const confirmBtn = document.getElementById("cls-confirm-btn");
    const printBtn = document.getElementById("cls-print-btn");
    const monthInput = document.getElementById("cls-month");
    let lastClosingPreview = null;
    let previewVersion = 0;

    monthInput.addEventListener("input", () => {
      previewVersion += 1;
      lastClosingPreview = null;
      confirmBtn.disabled = true;
      previewBox.innerHTML = `<div class="banner banner-info">Kỳ vừa đổi sang <strong>${escapeHtml(formatBillingMonth(monthInput.value))}</strong>. Vui lòng nhấn <strong>Kiểm tra số liệu</strong> để cập nhật.</div>`;
    });

    async function loadPreview() {
      const month = monthInput.value;
      const version = ++previewVersion;
      lastClosingPreview = null;
      confirmBtn.disabled = true;
      previewBox.innerHTML = `<div class="empty-state">Đang kiểm tra số liệu kỳ ${escapeHtml(formatBillingMonth(month))}...</div>`;
      try {
        const res = await apiRequest("/api/debt-closings/preview", {
          method: "POST",
          body: { billing_month: month },
        });
        if (version !== previewVersion) return false;
        lastClosingPreview = res;
        confirmBtn.disabled = res.already_closed || res.invoice_count === 0;
        const snapshot = res.already_closed ? closingByMonth.get(month) || null : null;
        const hasPostCloseCollection =
          snapshot && Number(snapshot.total_remaining) !== Number(res.total_remaining);
        const periodText = formatBillingMonth(month);
        const snapshotHtml = snapshot
          ? `
            <div data-closing-snapshot="true" style="margin-bottom:14px;">
              <h4 class="print-section-title" style="margin:0 0 8px;">Số liệu tại lúc chốt — Kỳ ${escapeHtml(periodText)}</h4>
              <div class="kpi-grid" style="margin-bottom:6px;">
                <div class="kpi-card"><div class="kpi-label">Phải thu lúc chốt</div><div class="kpi-value">${formatVnd(snapshot.total_receivable)} đ</div></div>
                <div class="kpi-card"><div class="kpi-label">Đã thu lúc chốt</div><div class="kpi-value text-success">${formatVnd(snapshot.total_collected)} đ</div></div>
                <div class="kpi-card"><div class="kpi-label">Còn nợ lúc chốt</div><div class="kpi-value text-danger">${formatVnd(snapshot.total_remaining)} đ</div></div>
              </div>
              <div class="muted" style="font-size:12.5px;">
                Người chốt: <strong>${escapeHtml(snapshot.closed_by_name || "—")}</strong> •
                Thời điểm chốt: <strong>${formatDateTime(snapshot.closed_at)}</strong>
                ${hasPostCloseCollection ? " • Đã có khoản thu bù sau chốt làm thay đổi Công nợ hiện hành bên dưới." : ""}
              </div>
            </div>
          `
          : "";

        previewBox.innerHTML = `
          <div id="cls-printable" data-closing-month="${escapeHtml(month)}">
            <div class="print-meta">
              <div><strong>Kỳ chốt sổ:</strong> ${escapeHtml(periodText)} (${res.already_closed ? "Đã chốt sổ" : "Chưa chốt sổ"})</div>
              <div><strong>Thời điểm xuất:</strong> ${escapeHtml(formatDateTime(new Date().toISOString()))}</div>
            </div>
            ${res.already_closed ? `<div class="banner banner-info" style="margin-bottom:10px;">Kỳ <strong>${escapeHtml(periodText)}</strong> đã chốt sổ trước đó. Số liệu chốt lịch sử được giữ nguyên và tách riêng với công nợ hiện hành.</div>` : ""}
            ${res.pending_reconciliation_count > 0 ? `<div class="banner banner-warning" style="margin-bottom:10px;">Cảnh báo (UC015 luồng 2a): Kỳ ${escapeHtml(periodText)} còn <strong>${res.pending_reconciliation_count}</strong> giao dịch chuyển khoản đang chờ đối soát! Nên đối soát xong trước khi chốt sổ.</div>` : ""}
            ${snapshotHtml}
            <h4 class="print-section-title" data-closing-live="true" style="margin:0 0 8px;">Số liệu công nợ hiện hành — Kỳ ${escapeHtml(periodText)}</h4>
            <div class="kpi-grid" style="margin-bottom:12px;">
              <div class="kpi-card"><div class="kpi-label">Phải thu kỳ (hiện hành)</div><div class="kpi-value">${formatVnd(res.total_receivable)} đ</div></div>
              <div class="kpi-card"><div class="kpi-label">Thực thu (hiện hành)</div><div class="kpi-value text-success">${formatVnd(res.total_collected)} đ</div></div>
              <div class="kpi-card"><div class="kpi-label">Còn dư nợ hiện hành (${res.unpaid_count} khoản)</div><div class="kpi-value text-danger">${formatVnd(res.total_remaining)} đ</div></div>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Hộ / Căn hộ</th><th>Khoản thu</th><th class="num">Còn nợ hiện hành (đ)</th><th>Hạn nộp</th></tr></thead>
                <tbody>
                  ${
                    res.unpaid_items.length
                      ? res.unpaid_items
                          .map(
                            (u) => `<tr>
                              <td><strong>${escapeHtml(u.household_code)}</strong> (Căn ${escapeHtml(u.apartment_number)})</td>
                              <td>${escapeHtml(u.fee_name)}</td>
                              <td class="num text-danger fw-700">${formatVnd(u.remaining_amount)}</td>
                              <td>${formatDate(u.due_date)}</td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="4" class="empty-state text-success">100% các hộ đã hoàn thành nghĩa vụ nộp phí trong kỳ!</td></tr>`
                  }
                </tbody>
              </table>
            </div>
          </div>
        `;
        return true;
      } catch (err) {
        if (version !== previewVersion) return false;
        if (err && err.status === 401) return false;
        previewBox.innerHTML = `<div class="banner banner-danger">${escapeHtml(err.message)}</div>`;
        return false;
      }
    }

    document.getElementById("cls-preview-btn").onclick = loadPreview;
    document.getElementById("cls-export-btn").onclick = () => {
      const m = monthInput.value;
      if (!m) {
        showToast("Vui lòng chọn kỳ chốt sổ trước khi xuất CSV.", "warning");
        return;
      }
      downloadFile(`/api/debt-closings/${m}/export`);
    };
    printBtn.onclick = async () => {
      const m = monthInput.value;
      if (!m) {
        showToast("Vui lòng chọn kỳ chốt sổ trước khi in.", "warning");
        return;
      }
      if (!lastClosingPreview || lastClosingPreview.billing_month !== m) {
        const ok = await loadPreview();
        if (!ok) return;
      }
      const printable = document.getElementById("cls-printable");
      if (!printable) {
        showToast("Chưa có số liệu chốt kỳ để in.", "warning");
        return;
      }
      printHtml(`<h2>BÁO CÁO CHỐT SỔ CÔNG NỢ KỲ ${escapeHtml(formatBillingMonth(m))}</h2>${printable.innerHTML}`);
    };
    confirmBtn.onclick = async () => {
      const preview = lastClosingPreview;
      const month = monthInput.value;
      if (!preview || preview.billing_month !== month || confirmBtn.disabled) return;
      const hasPending = preview.pending_reconciliation_count > 0;
      confirmBtn.disabled = true;
      const ok = await openConfirm({
        title: `Xác nhận chốt sổ kỳ ${formatBillingMonth(month)}`,
        message: hasPending
          ? `CẢNH BÁO: Kỳ <strong>${formatBillingMonth(month)}</strong> vẫn còn <strong>${preview.pending_reconciliation_count}</strong> giao dịch chuyển khoản chưa đối soát. Bạn có chắc chắn muốn chốt sổ và bảo lưu các giao dịch chờ này không?`
          : `Hệ thống sẽ lưu số liệu chốt sổ kỳ <strong>${formatBillingMonth(month)}</strong> và tự động gửi thông báo nhắc nợ tới các hộ còn dư nợ. Tiếp tục?`,
        danger: hasPending,
      });
      if (lastClosingPreview !== preview) return;
      if (!ok) {
        confirmBtn.disabled = false;
        return;
      }
      try {
        const res = await apiRequest("/api/debt-closings/close", {
          method: "POST",
          body: { billing_month: month, force_close: hasPending },
        });
        showToast(res.message, "success");
        await renderClosingTab();
      } catch (err) {
        showToast(err.message, "error");
        if (lastClosingPreview === preview) await loadPreview();
      }
    };

    await loadPreview();
  }

  // --- TAB 6: DANH MỤC KHOẢN THU (UC010) ---
  async function renderCategoriesTab() {
    tabBody.innerHTML = `<div class="card"><div class="empty-state">Đang tải danh mục khoản thu...</div></div>`;
    let res;
    try {
      res = await apiRequest("/api/fee-categories");
      // Khoản V2 quản lý ở tab riêng.
      res.items = (res.items || []).filter((fc) => fc.type !== "GUI_XE" && fc.type !== "THU_HO");
    } catch (err) {
      if (err && err.status === 401) return;
      tabBody.innerHTML = `
        <div class="banner banner-danger" role="alert" data-error-type="${isNetworkError(err) ? "network" : "request"}">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
            <span>${escapeHtml(err?.message || "Không thể tải danh mục khoản thu.")}</span>
            <button type="button" class="btn btn-outline btn-sm" id="fc-retry-btn">Thử lại</button>
          </div>
        </div>
      `;
      const retryBtn = document.getElementById("fc-retry-btn");
      if (retryBtn) retryBtn.onclick = renderCategoriesTab;
      return;
    }

    const fcById = new Map((res.items || []).map((fc) => [String(fc.id), fc]));
    tabBody.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Danh mục Khoản thu (Bắt buộc theo m² &amp; Đóng góp tự nguyện)</h3>
            <p class="card-subtitle">Tham chiếu đề bài: Phí dịch vụ 2.500–16.500 đ/m², Phí quản lý từ 7.000 đ/m². Xem mốc giá theo thời gian và lên lịch giá mới cho phí bắt buộc.</p>
          </div>
          ${isAdmin ? `<button type="button" class="btn btn-primary" id="fc-add-btn">+ Thêm khoản thu mới</button>` : ""}
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Tên khoản thu / Quỹ vận động</th>
                <th>Loại khoản thu</th>
                <th class="num">Đơn giá gốc (đ/m²)</th>
                <th>Hiệu lực</th>
                <th class="num">Ngày hạn</th>
                <th class="num">HĐ đã lập</th>
                <th>Trạng thái</th>
                <th style="text-align:right;">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              ${res.items
                .map(
                  (fc) => `
                <tr>
                  <td class="fw-600">${escapeHtml(fc.name)}</td>
                  <td>${renderBadge(fc.type)}</td>
                  <td class="num fw-600">${fc.type === "BAT_BUOC_DIEN_TICH" ? formatVnd(fc.unit_price) : "Tự nguyện"}</td>
                  <td>${formatDate(fc.start_date)} ${fc.end_date ? `→ ${formatDate(fc.end_date)}` : "→ Không thời hạn"}</td>
                  <td class="num">${fc.due_day || "—"}</td>
                  <td class="num">${fc.type === "BAT_BUOC_DIEN_TICH" ? fc.invoice_count ?? 0 : "—"}</td>
                  <td>${renderBadge(fc.status)}</td>
                  <td>
                    <div class="row-actions">
                      ${fc.type === "BAT_BUOC_DIEN_TICH" ? `<button type="button" class="btn btn-outline btn-sm" data-fc-prices="${fc.id}">Lịch sử giá</button>` : ""}
                      ${isAdmin ? `<button type="button" class="btn btn-outline btn-sm" data-fc-edit="${fc.id}">Sửa</button>` : ""}
                      ${isAdmin && fc.status === "ACTIVE" ? `<button type="button" class="btn btn-danger btn-sm" data-fc-del="${fc.id}">Ngừng</button>` : ""}
                    </div>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    const addBtn = document.getElementById("fc-add-btn");
    if (addBtn) addBtn.onclick = () => openFeeCategoryModal(null);

    tabBody.querySelectorAll("[data-fc-prices]").forEach((btn) => {
      btn.onclick = () => openFeePricesModal(fcById.get(btn.dataset.fcPrices));
    });
    tabBody.querySelectorAll("[data-fc-edit]").forEach((btn) => {
      btn.onclick = () => openFeeCategoryModal(fcById.get(btn.dataset.fcEdit));
    });
    tabBody.querySelectorAll("[data-fc-del]").forEach((btn) => {
      btn.onclick = async () => {
        const ok = await openConfirm({
          title: "Ngừng hiệu lực khoản thu",
          message: "Khoản thu ngừng hiệu lực sẽ không thể lập kỳ mới nhưng vẫn giữ toàn bộ lịch sử hóa đơn cũ. Tiếp tục?",
          danger: true,
        });
        if (!ok) return;
        try {
          const out = await apiRequest(`/api/fee-categories/${btn.dataset.fcDel}`, { method: "DELETE" });
          showToast(out.message, "success");
          renderCategoriesTab();
        } catch (err) {
          if (err && err.status === 401) return;
          showToast(err.message, "error");
        }
      };
    });
  }

  async function openFeePricesModal(fc) {
    if (!fc) return;
    const todayIso = getLocalTodayIso();
    const defaultStart = getNextDayIso(todayIso);
    openModal({
      title: `Lịch sử đơn giá — ${fc.name}`,
      bodyHtml: `
        <div class="banner banner-info" style="margin-bottom:12px;">
          <div><strong>Hiệu lực khoản thu:</strong> ${formatDate(fc.start_date)} ${fc.end_date ? `→ ${formatDate(fc.end_date)}` : "→ Không thời hạn"} • ${renderBadge(fc.status)}</div>
          <div style="margin-top:4px;font-size:12.5px;">Đã lập <strong>${fc.invoice_count ?? 0}</strong> hóa đơn. Hóa đơn đã phát hành giữ nguyên đơn giá tại thời điểm lập; giá đổi giữa tháng chỉ áp dụng từ kỳ tháng kế tiếp.</div>
        </div>
        <div id="fp-timeline-box"><div class="empty-state">Đang tải lịch sử đơn giá...</div></div>
        ${
          isAdmin
            ? `<hr style="border:none;border-top:1px solid var(--border);margin:16px 0;" />
               <h4 style="margin:0 0 8px;">Lên lịch đơn giá mới</h4>
               <form id="fp-schedule-form" class="form-stack" novalidate>
                 <div class="form-alert" hidden></div>
                 <div class="form-grid-2">
                   <div class="form-group">
                     <label for="fp-unit-price">Đơn giá mới (VNĐ / m²) <span class="req">*</span></label>
                     <input id="fp-unit-price" name="unit_price" type="number" step="100" min="0" value="${escapeHtml(fc.unit_price || "8000")}" required />
                     <span class="field-error" data-error-for="unit_price"></span>
                   </div>
                   <div class="form-group">
                     <label for="fp-start-date">Ngày bắt đầu áp dụng <span class="req">*</span></label>
                     <input id="fp-start-date" name="start_date" type="date" min="${defaultStart}" value="${defaultStart}" required />
                     <span class="field-error" data-error-for="start_date"></span>
                   </div>
                 </div>
                 <p class="form-hint">Ngày áp dụng phải sau hôm nay (${formatDate(todayIso)}) và không làm thay đổi các kỳ đã phát hành hóa đơn.</p>
               </form>`
            : ""
        }
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="fp-close-btn">Đóng</button>
        ${isAdmin ? `<button type="submit" form="fp-schedule-form" class="btn btn-primary" id="fp-submit-btn">Lưu mốc giá mới</button>` : ""}
      `,
    });
    document.getElementById("fp-close-btn").onclick = closeModal;

    const timelineBox = document.getElementById("fp-timeline-box");
    async function loadTimeline() {
      timelineBox.innerHTML = `<div class="empty-state">Đang tải lịch sử đơn giá...</div>`;
      try {
        const res = await apiRequest(`/api/fee-categories/${fc.id}/prices`);
        const items = res.items || [];
        if (!items.length) {
          timelineBox.innerHTML = `<div class="empty-state">Chưa có mốc đơn giá nào.</div>`;
          return;
        }
        timelineBox.innerHTML = `
          <div class="table-wrap">
            <table id="fp-timeline-table">
              <thead>
                <tr>
                  <th class="num">Đơn giá (đ/m²)</th>
                  <th>Từ ngày</th>
                  <th>Đến ngày</th>
                  <th>Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                ${items
                  .map(
                    (p) => `<tr>
                      <td class="num fw-700">${formatVnd(p.unit_price)}</td>
                      <td>${formatDate(p.start_date)}</td>
                      <td>${p.end_date ? formatDate(p.end_date) : "Không thời hạn"}</td>
                      <td>${renderPricePeriodStatusBadge(p, todayIso)}</td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
      } catch (err) {
        if (err && err.status === 401) return;
        timelineBox.innerHTML = `<div class="banner banner-danger" role="alert">${escapeHtml(err.message)}</div>`;
      }
    }

    await loadTimeline();

    if (isAdmin) {
      const form = document.getElementById("fp-schedule-form");
      const submitBtn = document.getElementById("fp-submit-btn");
      form.onsubmit = async (e) => {
        e.preventDefault();
        clearFormErrors(form);
        submitBtn.disabled = true;
        try {
          const out = await apiRequest(`/api/fee-categories/${fc.id}/prices`, {
            method: "POST",
            body: {
              unit_price: form.unit_price.value,
              start_date: form.start_date.value,
            },
          });
          showToast(out.message || "Đã lên lịch đơn giá mới.", "success");
          await loadTimeline();
          await renderCategoriesTab();
        } catch (err) {
          if (err && err.status === 401) return;
          showFormError(form, err.message, err.field);
        } finally {
          submitBtn.disabled = false;
        }
      };
    }
  }

  function openFeeCategoryModal(fc) {
    openModal({
      title: fc ? `Cập nhật khoản thu: ${fc.name}` : "Thêm khoản thu mới",
      bodyHtml: `
        <form id="fc-modal-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          ${
            fc && fc.type === "BAT_BUOC_DIEN_TICH"
              ? `<div class="banner banner-info">Lưu ý: Nếu khoản thu đã có hiệu lực, lịch sử giá hoặc hóa đơn đã lập, hãy dùng nút <strong>Lịch sử giá</strong> để lên lịch đơn giá mới (không sửa hồi tố).</div>`
              : ""
          }
          <div class="form-group">
            <label>Tên khoản thu / Đợt quyên góp <span class="req">*</span></label>
            <input name="name" type="text" value="${escapeHtml(fc?.name || "")}" placeholder="Ví dụ: Phí dịch vụ chung cư / Quỹ khuyến học" required />
            <span class="field-error" data-error-for="name"></span>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Loại khoản thu <span class="req">*</span></label>
              <select name="type" id="fc-type-sel">
                <option value="BAT_BUOC_DIEN_TICH" ${fc?.type === "BAT_BUOC_DIEN_TICH" ? "selected" : ""}>Bắt buộc theo diện tích (m²)</option>
                <option value="TU_NGUYEN" ${fc?.type === "TU_NGUYEN" ? "selected" : ""}>Đóng góp tự nguyện</option>
              </select>
            </div>
            <div class="form-group" id="fc-price-group">
              <label>Đơn giá (VNĐ / m²)</label>
              <input name="unit_price" type="number" step="100" min="0" value="${fc?.unit_price || "7000"}" />
              <span class="field-error" data-error-for="unit_price"></span>
            </div>
          </div>
          <div class="form-grid-3">
            <div class="form-group">
              <label>Ngày bắt đầu <span class="req">*</span></label>
              <input name="start_date" type="date" value="${escapeHtml(fc?.start_date || getLocalTodayIso())}" required />
              <span class="field-error" data-error-for="start_date"></span>
            </div>
            <div class="form-group">
              <label>Ngày kết thúc</label>
              <input name="end_date" type="date" value="${escapeHtml(fc?.end_date || "")}" />
              <span class="field-error" data-error-for="end_date"></span>
            </div>
            <div class="form-group">
              <label>Ngày hạn nộp (1–31)</label>
              <input name="due_day" type="number" min="1" max="31" value="${fc?.due_day || "25"}" />
              <span class="field-error" data-error-for="due_day"></span>
            </div>
          </div>
          ${
            fc
              ? `<div class="form-group">
                  <label>Trạng thái</label>
                  <select name="status">
                    <option value="ACTIVE" ${fc.status === "ACTIVE" ? "selected" : ""}>Hoạt động</option>
                    <option value="INACTIVE" ${fc.status === "INACTIVE" ? "selected" : ""}>Ngừng hiệu lực</option>
                  </select>
                </div>`
              : ""
          }
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="fc-cancel-btn">Hủy</button>
        <button type="submit" form="fc-modal-form" class="btn btn-primary">${fc ? "Lưu thay đổi" : "Tạo khoản thu"}</button>
      `,
    });
    document.getElementById("fc-cancel-btn").onclick = closeModal;
    const typeSel = document.getElementById("fc-type-sel");
    const priceGroup = document.getElementById("fc-price-group");
    const togglePrice = () => {
      priceGroup.hidden = typeSel.value === "TU_NGUYEN";
    };
    typeSel.onchange = togglePrice;
    togglePrice();

    const form = document.getElementById("fc-modal-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const payload = {
          name: form.name.value,
          type: form.type.value,
          unit_price: form.unit_price.value,
          start_date: form.start_date.value,
          end_date: form.end_date.value || null,
          due_day: form.due_day.value || null,
        };
        if (fc) {
          payload.status = form.status.value;
          await apiRequest(`/api/fee-categories/${fc.id}`, { method: "PUT", body: payload });
        } else {
          await apiRequest("/api/fee-categories", { method: "POST", body: payload });
        }
        closeModal();
        showToast("Đã lưu danh mục khoản thu.", "success");
        renderCategoriesTab();
      } catch (err) {
        showFormError(form, err.message, err.field);
      }
    };
  }

  await renderActiveTab();
}

// --- GIAO DIỆN CƯ DÂN: CÔNG NỢ & CHUYỂN KHOẢN (UC012 - UC013) ---
async function renderResidentBillingView(container, user) {
  if (!user.household_id) {
    container.innerHTML = `<div class="banner banner-warning">Tài khoản chưa được liên kết hộ gia đình.</div>`;
    return;
  }
  const [invRes, payRes, feeRes] = await Promise.all([
    apiRequest("/api/invoices?page_size=50"),
    apiRequest("/api/payments?page_size=50"),
    apiRequest("/api/fee-categories?type=TU_NGUYEN&status=ACTIVE"),
  ]);
  const voluntaryFunds = feeRes.items.filter((f) => f.is_open);

  container.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Tổng phí bắt buộc đã phát hành</div>
        <div class="kpi-value">${formatVnd(invRes.summary.total_amount)} đ</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Tổng đã thanh toán</div>
        <div class="kpi-value text-success">${formatVnd(invRes.summary.total_paid)} đ</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Công nợ còn lại</div>
        <div class="kpi-value ${Number(invRes.summary.total_remaining) > 0 ? "text-danger" : "text-success"}">${formatVnd(invRes.summary.total_remaining)} đ</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Chi tiết các khoản phải thu theo kỳ</h3>
          <p class="card-subtitle">Chuyển khoản trực tuyến gửi mã tham chiếu để Thủ quỹ đối soát (UC013)</p>
        </div>
        ${voluntaryFunds.length ? `<button type="button" class="btn btn-success btn-sm" id="res-donate-btn">+ Đóng góp Quỹ tự nguyện</button>` : ""}
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kỳ</th>
              <th>Khoản thu</th>
              <th class="num">Diện tích (m²)</th>
              <th class="num">Đơn giá (đ/m²)</th>
              <th class="num">Phí kỳ này (đ)</th>
              <th class="num">Nợ trước (đ)</th>
              <th class="num">Đã nộp (đ)</th>
              <th class="num">Còn nợ (đ)</th>
              <th>Hạn nộp</th>
              <th>Trạng thái</th>
              <th style="text-align:right;">Thanh toán</th>
            </tr>
          </thead>
          <tbody>
            ${
              invRes.items.length
                ? invRes.items
                    .map(
                      (i) => `
                  <tr>
                    <td class="mono">${formatBillingMonth(i.billing_month)}</td>
                    <td class="fw-600">${escapeHtml(i.fee_name)}</td>
                    ${formatInvoiceBasis(i).map((text) => `<td class="num">${text}</td>`).join("")}
                    <td class="num">${formatVnd(i.amount)}</td>
                    <td class="num">${formatVnd(i.previous_debt)}</td>
                    <td class="num text-success">${formatVnd(i.paid_amount)}</td>
                    <td class="num fw-700 ${Number(i.remaining_amount) > 0 ? "text-danger" : ""}">${formatVnd(i.remaining_amount)}</td>
                    <td>${formatDate(i.due_date)}</td>
                    <td>${renderBadge(i.status)}</td>
                    <td style="text-align:right;">
                      ${
                        Number(i.remaining_amount) > 0
                          ? `<button type="button" class="btn btn-primary btn-sm" data-tr-inv='${escapeHtml(JSON.stringify(i))}'>Chuyển khoản</button>`
                          : `<span class="muted">Hoàn tất</span>`
                      }
                    </td>
                  </tr>`
                    )
                    .join("")
                : `<tr><td colspan="11" class="empty-state">Chưa phát sinh khoản phí nào.</td></tr>`
            }
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Lịch sử giao dịch &amp; Biên lai của hộ</h3>
          <p class="card-subtitle">Giao dịch chuyển khoản chờ đối soát chưa làm giảm công nợ cho tới khi Thủ quỹ xác nhận</p>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Mã biên lai</th><th>Khoản thu / Quỹ</th><th>Hình thức &amp; Tham chiếu</th><th class="num">Số tiền (đ)</th><th>Thời điểm</th><th>Trạng thái</th><th style="text-align:right;">Biên lai</th></tr></thead>
          <tbody>
            ${
              payRes.items.length
                ? payRes.items
                    .map(
                      (p) => `
                  <tr>
                    <td class="mono fw-700">${escapeHtml(p.receipt_code)}</td>
                    <td>${escapeHtml(p.fee_name)}</td>
                    <td>${renderBadge(p.method)} ${p.reference_code ? `<span class="mono muted">${escapeHtml(p.reference_code)}</span>` : ""}</td>
                    <td class="num fw-600">${formatVnd(p.amount)}</td>
                    <td>${formatDateTime(p.paid_at)}</td>
                    <td>${renderBadge(p.status)}</td>
                    <td style="text-align:right;">
                      ${
                        p.status === "CONFIRMED"
                          ? `<button type="button" class="btn btn-outline btn-sm" data-res-rcp="${p.id}">Xem / In biên lai</button>`
                          : p.status === "PENDING_RECONCILIATION"
                            ? `<span class="muted" style="font-size:12.5px;" data-receipt-status="pending">Chờ xác nhận</span>`
                            : `<span class="text-danger" style="font-size:12.5px;" data-receipt-status="rejected">Không cấp biên lai</span>`
                      }
                    </td>
                  </tr>`
                    )
                    .join("")
                : `<tr><td colspan="7" class="empty-state">Chưa có giao dịch thanh toán nào.</td></tr>`
            }
          </tbody>
        </table>
      </div>
    </div>
  `;

  container.querySelectorAll("[data-tr-inv]").forEach((btn) => {
    btn.onclick = () => openResidentTransferModal(JSON.parse(btn.dataset.trInv), null);
  });
  const donBtn = document.getElementById("res-donate-btn");
  if (donBtn) {
    donBtn.onclick = () => openResidentTransferModal(null, voluntaryFunds);
  }
  container.querySelectorAll("[data-res-rcp]").forEach((btn) => {
    btn.onclick = async () => {
      if (btn.disabled) return;
      btn.disabled = true;
      try {
        const out = await apiRequest(`/api/payments/${btn.dataset.resRcp}/receipt`);
        renderReceiptModal(out.payment);
      } catch (err) {
        if (err && err.status === 401) return;
        showToast(err?.message || "Không thể tải biên lai giao dịch.", "error");
      } finally {
        btn.disabled = false;
      }
    };
  });

  function openResidentTransferModal(inv, funds) {
    openModal({
      title: inv ? `Chuyển khoản: ${inv.fee_name} (${formatBillingMonth(inv.billing_month)})` : "Đóng góp Quỹ tự nguyện bằng chuyển khoản",
      bodyHtml: `
        <form id="res-tr-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="banner banner-info">
            <div><strong>Thông tin tài khoản Ban Quản trị BlueMoon:</strong></div>
            <div>Ngân hàng: <strong>Vietcombank — CN Hà Tây</strong> • Số TK: <strong class="mono">0691000388888</strong></div>
            <div>Chủ TK: <strong>BAN QUAN TRI CHUNG CU BLUEMOON</strong></div>
            <div>Nội dung gợi ý: <strong class="mono">${escapeHtml(user.household_code || "")} ${inv ? escapeHtml(inv.billing_month) : "QUY TU NGUYEN"}</strong></div>
            <div style="margin-top:4px;font-size:12.5px;">Giao dịch sau khi gửi sẽ ở trạng thái <strong>Chờ đối soát</strong> và chỉ cấp biên lai sau khi Thủ quỹ xác nhận.</div>
          </div>
          ${
            !inv
              ? `<div class="form-group">
                  <label>Chọn quỹ vận động <span class="req">*</span></label>
                  <select name="fee_category_id">${funds.map((f) => `<option value="${f.id}">${escapeHtml(f.name)}</option>`).join("")}</select>
                </div>`
              : ""
          }
          <div class="form-grid-2">
            <div class="form-group">
              <label>Số tiền đã chuyển (VNĐ) <span class="req">*</span></label>
              <input name="amount" type="number" step="100" min="1" value="${inv ? escapeHtml(inv.remaining_amount) : "200000"}" required />
              <span class="field-error" data-error-for="amount"></span>
            </div>
            <div class="form-group">
              <label>Mã tham chiếu giao dịch ngân hàng <span class="req">*</span></label>
              <input name="reference_code" type="text" placeholder="Ví dụ: FT2633199988" required />
              <span class="field-error" data-error-for="reference_code"></span>
            </div>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="res-tr-cancel">Hủy</button>
        <button type="submit" form="res-tr-form" class="btn btn-primary" id="res-tr-submit">Gửi thông tin đối soát</button>
      `,
    });
    document.getElementById("res-tr-cancel").onclick = closeModal;
    const form = document.getElementById("res-tr-form");
    const submitBtn = document.getElementById("res-tr-submit");
    let isSubmitting = false;
    form.onsubmit = async (e) => {
      e.preventDefault();
      if (isSubmitting || submitBtn.disabled) return;
      clearFormErrors(form);
      isSubmitting = true;
      submitBtn.disabled = true;
      submitBtn.textContent = "Đang gửi...";
      try {
        const res = await apiRequest("/api/payments/transfer", {
          method: "POST",
          body: {
            invoice_id: inv ? inv.id : null,
            fee_category_id: inv ? inv.fee_category_id : form.fee_category_id.value,
            amount: form.amount.value,
            reference_code: form.reference_code.value,
          },
        });
        closeModal();
        showToast(res.message, "success");
        renderResidentBillingView(container, user);
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      } finally {
        isSubmitting = false;
        if (submitBtn && submitBtn.isConnected) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Gửi thông tin đối soát";
        }
      }
    };
  }
}
