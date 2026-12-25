/**
 * V2: tab Gửi xe & Thu hộ. Nhập số xe hoặc số tiền theo hộ rồi phát hành thành hóa đơn của kỳ.
 */

import { apiRequest, buildQuery } from "../api.js";
import { escapeHtml, formatBillingMonth, formatVnd, openConfirm, showToast } from "../utils.js";

const SERVICES = [
  ["XE_MAY", "Phí gửi xe máy (70.000 đ/xe/tháng)"],
  ["O_TO", "Phí gửi ô tô (1.200.000 đ/xe/tháng)"],
  ["DIEN", "Thu hộ tiền điện"],
  ["NUOC", "Thu hộ tiền nước"],
  ["INTERNET", "Thu hộ internet"],
];

export function renderServiceFeesTab(tabBody, defaultMonth) {
  tabBody.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Gửi xe &amp; Thu hộ điện, nước, internet (V2)</h3>
          <p class="card-subtitle">Phí gửi xe = Số xe × Đơn giá. Thu hộ nhập đúng số tiền theo thông báo của nhà cung cấp. Hộ để trống hoặc nhập 0 được bỏ qua.</p>
        </div>
      </div>
      <div class="toolbar">
        <div class="toolbar-filters">
          <div class="form-group">
            <label for="sv-month">Kỳ thu <span class="req">*</span></label>
            <input type="month" id="sv-month" value="${defaultMonth}" />
          </div>
          <div class="form-group" style="min-width:280px;">
            <label for="sv-service">Khoản thu <span class="req">*</span></label>
            <select id="sv-service">
              ${SERVICES.map(([code, label]) => `<option value="${code}">${label}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="toolbar-actions">
          <strong id="sv-total" aria-live="polite"></strong>
          <button type="button" class="btn btn-primary" id="sv-issue-btn" disabled>Phát hành hóa đơn</button>
        </div>
      </div>
      <div id="sv-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
      <div id="sv-sheet"></div>
    </div>
  `;

  const monthEl = tabBody.querySelector("#sv-month");
  const serviceEl = tabBody.querySelector("#sv-service");
  const issueBtn = tabBody.querySelector("#sv-issue-btn");
  const totalEl = tabBody.querySelector("#sv-total");
  const errorEl = tabBody.querySelector("#sv-error");
  const sheetEl = tabBody.querySelector("#sv-sheet");
  let sheet = null;
  let loadVersion = 0;

  const showError = (message) => {
    errorEl.textContent = message || "";
    errorEl.hidden = !message;
  };
  const inputs = () => [...sheetEl.querySelectorAll("[data-sv-household]")];
  const amountOf = (input) => Number(input.value || 0) * Number(sheet.unit_price ?? 1);

  function updateTotal() {
    const filled = inputs().filter((input) => Number(input.value) > 0);
    inputs().forEach((input) => {
      const cell = sheetEl.querySelector(`[data-sv-amount="${input.dataset.svHousehold}"]`);
      if (cell) cell.textContent = formatVnd(amountOf(input));
    });
    const total = filled.reduce((sum, input) => sum + amountOf(input), 0);
    totalEl.textContent = filled.length ? `${filled.length} hộ, tổng ${formatVnd(total)} đ` : "";
    issueBtn.disabled = !filled.length;
    return { count: filled.length, total };
  }

  async function loadSheet() {
    const version = ++loadVersion;
    sheet = null;
    issueBtn.disabled = true;
    totalEl.textContent = "";
    showError("");
    sheetEl.innerHTML = `<div class="empty-state">Đang tải danh sách hộ...</div>`;
    let res;
    try {
      res = await apiRequest(`/api/service-fees${buildQuery({ service: serviceEl.value, billing_month: monthEl.value })}`);
    } catch (err) {
      if (version !== loadVersion || err?.status === 401) return;
      sheetEl.innerHTML = "";
      showError(err?.message || "Không thể tải danh sách hộ.");
      return;
    }
    // Người dùng có thể đã đổi kỳ, đổi khoản hoặc rời tab trong lúc chờ.
    if (version !== loadVersion || !sheetEl.isConnected) return;
    sheet = res;
    const isParking = sheet.unit_price !== null;
    sheetEl.innerHTML = `
      ${sheet.is_closed_period ? `<div class="banner banner-info" style="margin-bottom:12px;">Kỳ ${formatBillingMonth(sheet.billing_month)} đã chốt sổ nên chỉ xem được.</div>` : ""}
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Hộ</th>
              <th>Chủ hộ</th>
              <th class="num">Nợ kỳ trước (đ)</th>
              <th class="num">${isParking ? "Số xe" : "Số tiền (đ)"}</th>
              ${isParking ? `<th class="num">Thành tiền (đ)</th>` : ""}
              <th>Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            ${sheet.items
              .map((row) => {
                const issued = row.issued_amount !== null;
                const editable = !issued && !sheet.is_closed_period;
                const current = isParking ? row.issued_quantity : formatVnd(row.issued_amount);
                return `
                  <tr>
                    <td><strong>${escapeHtml(row.household_code)}</strong> (Căn ${escapeHtml(row.apartment_number)})</td>
                    <td>${escapeHtml(row.head_name || "—")}</td>
                    <td class="num">${formatVnd(row.previous_debt)}</td>
                    <td class="num">${
                      editable
                        ? `<input type="number" min="0" step="${isParking ? 1 : "any"}" ${isParking ? `max="20"` : ""}
                             data-sv-household="${row.household_id}" value="${row.suggested_quantity ?? ""}"
                             aria-label="${isParking ? "Số xe" : "Số tiền"} hộ ${escapeHtml(row.household_code)}"
                             style="width:${isParking ? 80 : 140}px;text-align:right;" />`
                        : issued ? current : "—"
                    }</td>
                    ${isParking ? `<td class="num" ${editable ? `data-sv-amount="${row.household_id}"` : ""}>${issued ? formatVnd(row.issued_amount) : "0"}</td>` : ""}
                    <td>${
                      issued
                        ? `<span class="badge badge-success">Đã phát hành</span>`
                        : `<span class="badge badge-neutral">Chưa phát hành</span>`
                    }</td>
                  </tr>`;
              })
              .join("")}
          </tbody>
        </table>
      </div>
    `;
    inputs().forEach((input) => {
      input.oninput = () => {
        showError("");
        updateTotal();
      };
    });
    updateTotal();
  }

  issueBtn.onclick = async () => {
    showError("");
    const invalid = inputs().find((input) => !input.checkValidity());
    if (invalid) {
      invalid.focus();
      showError(sheet.unit_price !== null ? "Số xe phải là số nguyên từ 0 đến 20." : "Số tiền thu hộ không hợp lệ.");
      return;
    }
    const { count, total } = updateTotal();
    const body = {
      service: sheet.service,
      billing_month: sheet.billing_month,
      items: inputs().map((input) => ({ household_id: Number(input.dataset.svHousehold), value: input.value })),
    };
    const ok = await openConfirm({
      title: "Phát hành hóa đơn",
      message: `Phát hành <strong>${escapeHtml(sheet.name)}</strong> kỳ ${formatBillingMonth(sheet.billing_month)} cho <strong>${count} hộ</strong>, tổng <strong>${formatVnd(total)} đ</strong>? Hóa đơn đã phát hành không sửa được.`,
      confirmText: "Phát hành",
    });
    if (!ok) return;
    issueBtn.disabled = true;
    try {
      const out = await apiRequest("/api/service-fees/issue", { method: "POST", body });
      showToast(out.message, "success");
      await loadSheet();
    } catch (err) {
      if (err?.status === 401) return;
      showError(err?.message || "Không thể phát hành hóa đơn.");
      issueBtn.disabled = false;
    }
  };
  monthEl.onchange = loadSheet;
  serviceEl.onchange = loadSheet;
  loadSheet();
}
