/**
 * Màn hình Quản lý Căn hộ, Hộ gia đình, Nhân khẩu, Tạm trú/Tạm vắng & Nhập CSV (UC005 - UC007)
 */

import { apiRequest, buildQuery, downloadFile, isNetworkError } from "../api.js";
import {
  clearFormErrors,
  closeModal,
  escapeHtml,
  formatArea,
  formatDate,
  openConfirm,
  openModal,
  renderBadge,
  renderPagination,
  showFormError,
  showToast,
} from "../utils.js";

function renderInlineErrorBanner(el, err, { title, fallbackMessage, retryId, onRetry }) {
  if (!el) return;
  const network = isNetworkError(err);
  const heading = network ? "Mất kết nối tới máy chủ" : title;
  const message = err?.message || fallbackMessage;
  el.hidden = false;
  el.dataset.errorType = network ? "network" : "request";
  el.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
      <div>
        <strong>${escapeHtml(heading)}</strong>
        <div>${escapeHtml(message)}</div>
      </div>
      <button type="button" class="btn btn-outline btn-sm" id="${retryId}" data-retry-list>Thử lại</button>
    </div>
  `;
  const retryBtn = document.getElementById(retryId);
  if (retryBtn) {
    retryBtn.onclick = () => {
      retryBtn.disabled = true;
      retryBtn.textContent = "Đang thử lại...";
      onRetry();
    };
  }
}

function clearInlineErrorBanner(el) {
  if (!el) return;
  el.hidden = true;
  el.innerHTML = "";
  el.removeAttribute("data-error-type");
}

function renderEmptyTableRow({ colSpan, stateName, emptyMessage, filteredEmptyMessage, hasFilters, onClearFilters }) {
  const msg = hasFilters ? filteredEmptyMessage : emptyMessage;
  return `
    <tr data-empty-state="${stateName}" data-filtered="${hasFilters ? "true" : "false"}">
      <td colspan="${colSpan}" class="empty-state">
        <div>${escapeHtml(msg)}</div>
        ${
          hasFilters && typeof onClearFilters === "function"
            ? `<button type="button" class="btn btn-outline btn-sm" style="margin-top:8px;" data-clear-filters="${stateName}">Xóa bộ lọc</button>`
            : ""
        }
      </td>
    </tr>
  `;
}

function bindSearchInput(inputEl, onTrigger) {
  if (!inputEl) return;
  let timer = null;
  inputEl.addEventListener("input", (e) => {
    clearTimeout(timer);
    const val = e.target.value;
    timer = setTimeout(() => onTrigger(val), 260);
  });
  inputEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      clearTimeout(timer);
      onTrigger(e.target.value);
    }
  });
}

export async function renderHouseholdsView(container, { user, navigate }) {
  if (user.role === "CU_DAN") {
    await renderResidentHouseholdView(container, user, navigate);
    return;
  }

  const isAdmin = user.role === "ADMIN_BQT";
  const viewState = {
    tab: "households",
    hh: { keyword: "", status: "", page: 1 },
    apt: { keyword: "", status: "", page: 1 },
    res: { keyword: "", status: "", page: 1 },
    rec: { keyword: "", type: "", validity: "", page: 1 },
  };
  const requestSeq = { hh: 0, apt: 0, res: 0, rec: 0, imp: 0 };

  container.innerHTML = `
    <div class="tabs-bar" role="tablist">
      <button type="button" class="tab-btn active" data-tab="households">Hộ gia đình</button>
      <button type="button" class="tab-btn" data-tab="apartments">Căn hộ</button>
      <button type="button" class="tab-btn" data-tab="residents">Nhân khẩu</button>
      <button type="button" class="tab-btn" data-tab="records">Tạm trú / Tạm vắng</button>
      ${isAdmin ? `<button type="button" class="tab-btn" data-tab="import">Nhập dữ liệu CSV</button>` : ""}
    </div>
    ${
      !isAdmin
        ? `<div class="banner banner-info">Chế độ tra cứu dành cho Thủ quỹ: Dữ liệu CCCD được ẩn một phần theo Nghị định 13/2023/NĐ-CP và chỉ có quyền xem.</div>`
        : ""
    }
    <div id="hh-tab-content"></div>
  `;

  const tabContent = document.getElementById("hh-tab-content");
  const tabs = container.querySelectorAll("[data-tab]");
  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      viewState.tab = btn.dataset.tab;
      tabs.forEach((b) => b.classList.toggle("active", b === btn));
      renderActiveTab();
    });
  });

  async function renderActiveTab() {
    if (viewState.tab === "households") await renderHouseholdsTab();
    else if (viewState.tab === "apartments") await renderApartmentsTab();
    else if (viewState.tab === "residents") await renderResidentsTab();
    else if (viewState.tab === "records") await renderRecordsTab();
    else if (viewState.tab === "import") await renderImportTab();
  }

  // --- TAB 1: HỘ GIA ĐÌNH ---
  async function renderHouseholdsTab() {
    tabContent.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:250px;">
              <label for="hh-search">Tìm kiếm hộ / căn hộ / chủ hộ / CCCD</label>
              <input type="text" id="hh-search" value="${escapeHtml(viewState.hh.keyword)}" placeholder="Nhập mã hộ, số căn hộ, tên, CCCD..." />
            </div>
            <div class="form-group" style="min-width:160px;">
              <label for="hh-status">Trạng thái</label>
              <select id="hh-status">
                <option value="">Tất cả</option>
                <option value="ACTIVE" ${viewState.hh.status === "ACTIVE" ? "selected" : ""}>Hoạt động</option>
                <option value="MOVED_OUT" ${viewState.hh.status === "MOVED_OUT" ? "selected" : ""}>Đã chuyển đi</option>
                <option value="INACTIVE" ${viewState.hh.status === "INACTIVE" ? "selected" : ""}>Ngừng hiệu lực</option>
              </select>
            </div>
          </div>
          <div class="toolbar-actions">
            ${isAdmin ? `<button type="button" class="btn btn-primary" id="hh-add-btn">+ Thêm hộ gia đình</button>` : ""}
          </div>
        </div>
        <div id="hh-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Mã hộ</th>
                <th>Căn hộ / Tầng</th>
                <th class="num">Diện tích (m²)</th>
                <th>Chủ hộ</th>
                <th>Điện thoại</th>
                <th class="num">Nhân khẩu</th>
                <th>Trạng thái</th>
                <th style="text-align:right;">Thao tác</th>
              </tr>
            </thead>
            <tbody id="hh-tbody"></tbody>
          </table>
        </div>
        <div class="pagination" id="hh-pagination"></div>
      </div>
    `;

    const searchInput = document.getElementById("hh-search");
    const statusSelect = document.getElementById("hh-status");
    const errorEl = document.getElementById("hh-error");
    const tbody = document.getElementById("hh-tbody");
    const paginationEl = document.getElementById("hh-pagination");

    function clearHouseholdFilters() {
      viewState.hh.keyword = "";
      viewState.hh.status = "";
      viewState.hh.page = 1;
      searchInput.value = "";
      statusSelect.value = "";
      loadData();
    }

    async function loadData() {
      if (viewState.tab !== "households" || !document.getElementById("hh-tbody")) return;
      const reqId = ++requestSeq.hh;
      clearInlineErrorBanner(errorEl);
      tbody.innerHTML = `<tr data-loading-state="households"><td colspan="8" class="empty-state">Đang tải danh sách hộ gia đình...</td></tr>`;

      try {
        const qs = buildQuery({ ...viewState.hh, page_size: 12 });
        const res = await apiRequest(`/api/households${qs}`);
        if (reqId !== requestSeq.hh || viewState.tab !== "households" || !document.getElementById("hh-tbody")) return;

        if (res.total > 0 && res.items.length === 0 && viewState.hh.page > 1) {
          viewState.hh.page = Math.max(1, Math.ceil(res.total / res.page_size));
          await loadData();
          return;
        }

        const hasFilters = Boolean(viewState.hh.keyword.trim() || viewState.hh.status);
        if (!res.items.length) {
          tbody.innerHTML = renderEmptyTableRow({
            colSpan: 8,
            stateName: "households",
            emptyMessage: "Chưa có hộ gia đình nào trong hệ thống.",
            filteredEmptyMessage: "Không tìm thấy hộ gia đình phù hợp với từ khóa hoặc bộ lọc.",
            hasFilters,
            onClearFilters: clearHouseholdFilters,
          });
          const clearBtn = tbody.querySelector('[data-clear-filters="households"]');
          if (clearBtn) clearBtn.onclick = clearHouseholdFilters;
        } else {
          tbody.innerHTML = res.items
            .map(
              (h) => `
            <tr>
              <td class="mono fw-700">${escapeHtml(h.household_code)}</td>
              <td>Căn <strong>${escapeHtml(h.apartment_number)}</strong> (Tầng ${h.floor})</td>
              <td class="num">${formatArea(h.area)}</td>
              <td>${escapeHtml(h.head_name || "Chưa gán chủ hộ")}</td>
              <td>${escapeHtml(h.phone || "—")}</td>
              <td class="num">${h.member_count} ${h.temp_resident_count ? `<span class="muted">(${h.temp_resident_count} tạm trú)</span>` : ""}</td>
              <td>${renderBadge(h.status)}</td>
              <td>
                <div class="row-actions">
                  <button type="button" class="btn btn-outline btn-sm" data-hh-detail="${h.id}">Chi tiết</button>
                  ${isAdmin ? `<button type="button" class="btn btn-outline btn-sm" data-hh-edit="${h.id}">Sửa</button>` : ""}
                  ${isAdmin ? `<button type="button" class="btn btn-danger btn-sm" data-hh-del="${h.id}" data-hh-code="${escapeHtml(h.household_code)}">Ngừng</button>` : ""}
                </div>
              </td>
            </tr>`
            )
            .join("");
        }

        tbody.querySelectorAll("[data-hh-detail]").forEach((btn) => {
          btn.onclick = () => showHouseholdDetailModal(Number(btn.dataset.hhDetail));
        });
        tbody.querySelectorAll("[data-hh-edit]").forEach((btn) => {
          btn.onclick = () => openHouseholdFormModal(Number(btn.dataset.hhEdit));
        });
        tbody.querySelectorAll("[data-hh-del]").forEach((btn) => {
          btn.onclick = async () => {
            const ok = await openConfirm({
              title: "Ngừng hiệu lực hộ gia đình",
              message: `Xác nhận ngừng hiệu lực / xóa hộ <strong>${escapeHtml(btn.dataset.hhCode)}</strong>? Nếu đã phát sinh hóa đơn hoặc nhân khẩu, hệ thống sẽ ngừng hiệu lực mềm để bảo toàn lịch sử.`,
              danger: true,
            });
            if (!ok) return;
            try {
              const out = await apiRequest(`/api/households/${btn.dataset.hhDel}`, { method: "DELETE" });
              showToast(out.message, "success");
              loadData();
            } catch (err) {
              if (err && err.status === 401) return;
              showToast(err.message, "error");
            }
          };
        });

        renderPagination(paginationEl, {
          page: res.page,
          pageSize: res.page_size,
          total: res.total,
          onPageChange: (p) => {
            viewState.hh.page = p;
            loadData();
          },
        });
      } catch (err) {
        if (reqId !== requestSeq.hh || viewState.tab !== "households" || !document.getElementById("hh-tbody")) return;
        if (err && err.status === 401) return;
        tbody.innerHTML = `<tr data-error-state="households"><td colspan="8" class="empty-state">Không thể tải danh sách hộ gia đình.</td></tr>`;
        paginationEl.innerHTML = "";
        renderInlineErrorBanner(errorEl, err, {
          title: "Không thể tải danh sách hộ gia đình",
          fallbackMessage: "Đã xảy ra lỗi khi tải dữ liệu hộ gia đình.",
          retryId: "hh-retry-btn",
          onRetry: loadData,
        });
      }
    }

    bindSearchInput(searchInput, (val) => {
      viewState.hh.keyword = val;
      viewState.hh.page = 1;
      loadData();
    });
    statusSelect.addEventListener("change", (e) => {
      viewState.hh.status = e.target.value;
      viewState.hh.page = 1;
      loadData();
    });
    const addBtn = document.getElementById("hh-add-btn");
    if (addBtn) addBtn.onclick = () => openHouseholdFormModal(null, loadData);

    await loadData();
  }

  async function showHouseholdDetailModal(hhId) {
    try {
      const res = await apiRequest(`/api/households/${hhId}`);
      const hh = res.household;
      openModal({
        title: `Hồ sơ Hộ ${hh.household_code} — Căn hộ ${hh.apartment_number}`,
        bodyHtml: `
          <div class="banner banner-info" style="margin-bottom:14px;">
            <div><strong>Căn hộ ${escapeHtml(hh.apartment_number)}</strong> • Tầng ${hh.floor} • Diện tích: <strong>${formatArea(hh.area)} m²</strong></div>
            <div>Chủ hộ: <strong>${escapeHtml(hh.head_name || "Chưa gán")}</strong> • SĐT: ${escapeHtml(hh.phone || "—")} • Trạng thái: ${renderBadge(hh.status)}</div>
          </div>
          <h4 style="margin:0 0 8px;">Danh sách nhân khẩu (${hh.members.length})</h4>
          <div class="table-wrap" style="margin-bottom:14px;">
            <table>
              <thead><tr><th>Họ tên</th><th>Ngày sinh</th><th>Giới tính</th><th>${isAdmin ? "CCCD" : "CCCD (đã ẩn)"}</th><th>Quan hệ</th><th>Cư trú</th></tr></thead>
              <tbody>
                ${
                  hh.members.length
                    ? hh.members
                        .map(
                          (m) => `<tr>
                            <td class="fw-600">${escapeHtml(m.full_name)}</td>
                            <td>${formatDate(m.date_of_birth)}</td>
                            <td>${escapeHtml(m.gender || "—")}</td>
                            <td class="mono">${escapeHtml(m.id_number || "—")}</td>
                            <td>${escapeHtml(m.relationship || "—")}</td>
                            <td>${renderBadge(m.status)}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="6" class="empty-state">Chưa có nhân khẩu.</td></tr>`
                }
              </tbody>
            </table>
          </div>
          <h4 style="margin:0 0 8px;">Lịch sử tạm trú / tạm vắng / biến động</h4>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Nhân khẩu</th><th>Loại</th><th>Từ ngày</th><th>Đến ngày</th><th>Lý do</th></tr></thead>
              <tbody>
                ${
                  hh.residence_records.length
                    ? hh.residence_records
                        .map(
                          (rec) => `<tr>
                            <td>${escapeHtml(rec.resident_name)}</td>
                            <td>${renderBadge(rec.type)}</td>
                            <td>${formatDate(rec.from_date)}</td>
                            <td>${formatDate(rec.to_date)}</td>
                            <td>${escapeHtml(rec.reason || "—")}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="5" class="empty-state">Chưa có biến động cư trú.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        `,
        footerHtml: `<button type="button" class="btn btn-primary" id="hh-det-close">Đóng</button>`,
      });
      document.getElementById("hh-det-close").onclick = closeModal;
    } catch (err) {
      if (err && err.status === 401) return;
      showToast(err.message || "Không thể tải chi tiết hộ gia đình.", "error");
    }
  }

  async function openHouseholdFormModal(hhId, onSaved = null) {
    let existing = null;
    let apts = null;
    try {
      if (hhId) {
        const det = await apiRequest(`/api/households/${hhId}`);
        existing = det.household;
      }
      apts = await apiRequest("/api/apartments?page_size=200");
    } catch (err) {
      if (err && err.status === 401) return;
      showToast(err.message || "Không thể tải dữ liệu hộ gia đình.", "error");
      return;
    }

    const aptOptions = apts.items
      .filter((a) => a.status === "VACANT" || (existing && a.id === existing.apartment_id))
      .map(
        (a) =>
          `<option value="${a.id}" ${existing && a.id === existing.apartment_id ? "selected" : ""}>Căn ${escapeHtml(a.apartment_number)} (Tầng ${a.floor}, ${formatArea(a.area)} m²)</option>`
      )
      .join("");

    const headOptions = existing
      ? `<option value="">-- Chưa chọn --</option>` +
        existing.members
          .map((m) => `<option value="${m.id}" ${existing.head_resident_id === m.id ? "selected" : ""}>${escapeHtml(m.full_name)} (${escapeHtml(m.relationship || "")})</option>`)
          .join("")
      : "";

    openModal({
      title: existing ? `Sửa hộ ${existing.household_code}` : "Thêm hộ gia đình mới",
      bodyHtml: `
        <form id="hh-modal-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Mã hộ gia đình <span class="req">*</span></label>
              <input name="household_code" type="text" value="${escapeHtml(existing?.household_code || "")}" placeholder="Ví dụ: H1505" required />
              <span class="field-error" data-error-for="household_code"></span>
            </div>
            <div class="form-group">
              <label>Căn hộ <span class="req">*</span></label>
              <select name="apartment_id" ${existing ? "disabled" : ""}>${aptOptions}</select>
              <span class="field-error" data-error-for="apartment_id"></span>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Số điện thoại liên hệ</label>
              <input name="phone" type="tel" value="${escapeHtml(existing?.phone || "")}" placeholder="0912345678" />
              <span class="field-error" data-error-for="phone"></span>
            </div>
            <div class="form-group">
              <label>Trạng thái hộ</label>
              <select name="status">
                <option value="ACTIVE" ${existing?.status === "ACTIVE" ? "selected" : ""}>Hoạt động</option>
                <option value="MOVED_OUT" ${existing?.status === "MOVED_OUT" ? "selected" : ""}>Đã chuyển đi</option>
                <option value="INACTIVE" ${existing?.status === "INACTIVE" ? "selected" : ""}>Ngừng hiệu lực</option>
              </select>
            </div>
          </div>
          ${
            existing
              ? `<div class="form-group">
                  <label>Chủ hộ đại diện</label>
                  <select name="head_resident_id">${headOptions}</select>
                  <span class="field-error" data-error-for="head_resident_id"></span>
                </div>`
              : ""
          }
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="hh-cancel-btn">Hủy</button>
        <button type="submit" form="hh-modal-form" class="btn btn-primary">${existing ? "Lưu thay đổi" : "Tạo hộ gia đình"}</button>
      `,
    });

    document.getElementById("hh-cancel-btn").onclick = closeModal;
    const form = document.getElementById("hh-modal-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const payload = {
          household_code: form.household_code.value,
          phone: form.phone.value,
          status: form.status.value,
        };
        if (!existing) {
          payload.apartment_id = form.apartment_id.value;
          await apiRequest("/api/households", { method: "POST", body: payload });
        } else {
          payload.head_resident_id = form.head_resident_id.value || null;
          await apiRequest(`/api/households/${existing.id}`, { method: "PUT", body: payload });
        }
        closeModal();
        showToast("Đã lưu thông tin hộ gia đình.", "success");
        if (typeof onSaved === "function") onSaved();
        else renderHouseholdsTab();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      }
    };
  }

  // --- TAB 2: CĂN HỘ ---
  async function renderApartmentsTab() {
    tabContent.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:220px;">
              <label for="apt-search">Tìm theo số căn hộ / mã hộ</label>
              <input type="text" id="apt-search" value="${escapeHtml(viewState.apt.keyword)}" placeholder="Ví dụ: 1201, 1505..." />
            </div>
            <div class="form-group" style="min-width:150px;">
              <label for="apt-status">Trạng thái</label>
              <select id="apt-status">
                <option value="">Tất cả</option>
                <option value="OCCUPIED" ${viewState.apt.status === "OCCUPIED" ? "selected" : ""}>Đang ở</option>
                <option value="VACANT" ${viewState.apt.status === "VACANT" ? "selected" : ""}>Còn trống</option>
                <option value="INACTIVE" ${viewState.apt.status === "INACTIVE" ? "selected" : ""}>Ngừng sử dụng</option>
              </select>
            </div>
          </div>
          <div class="toolbar-actions">
            ${isAdmin ? `<button type="button" class="btn btn-primary" id="apt-add-btn">+ Thêm căn hộ</button>` : ""}
          </div>
        </div>
        <div id="apt-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Số căn hộ</th>
                <th class="num">Tầng</th>
                <th class="num">Diện tích (m²)</th>
                <th>Hộ đang ở</th>
                <th>Trạng thái</th>
                <th style="text-align:right;">Thao tác</th>
              </tr>
            </thead>
            <tbody id="apt-tbody"></tbody>
          </table>
        </div>
        <div class="pagination" id="apt-pagination"></div>
      </div>
    `;

    const searchInput = document.getElementById("apt-search");
    const statusSelect = document.getElementById("apt-status");
    const errorEl = document.getElementById("apt-error");
    const tbody = document.getElementById("apt-tbody");
    const paginationEl = document.getElementById("apt-pagination");

    function clearApartmentFilters() {
      viewState.apt.keyword = "";
      viewState.apt.status = "";
      viewState.apt.page = 1;
      searchInput.value = "";
      statusSelect.value = "";
      loadApts();
    }

    async function loadApts() {
      if (viewState.tab !== "apartments" || !document.getElementById("apt-tbody")) return;
      const reqId = ++requestSeq.apt;
      clearInlineErrorBanner(errorEl);
      tbody.innerHTML = `<tr data-loading-state="apartments"><td colspan="6" class="empty-state">Đang tải danh sách căn hộ...</td></tr>`;

      try {
        const res = await apiRequest(`/api/apartments${buildQuery({ ...viewState.apt, page_size: 12 })}`);
        if (reqId !== requestSeq.apt || viewState.tab !== "apartments" || !document.getElementById("apt-tbody")) return;

        if (res.total > 0 && res.items.length === 0 && viewState.apt.page > 1) {
          viewState.apt.page = Math.max(1, Math.ceil(res.total / res.page_size));
          await loadApts();
          return;
        }

        const aptById = new Map(res.items.map((a) => [String(a.id), a]));
        const hasFilters = Boolean(viewState.apt.keyword.trim() || viewState.apt.status);
        tbody.innerHTML = res.items.length
          ? res.items
              .map(
                (a) => `
            <tr>
              <td class="mono fw-700">${escapeHtml(a.apartment_number)}</td>
              <td class="num">${a.floor}</td>
              <td class="num fw-600">${formatArea(a.area)}</td>
              <td>${a.active_household_code ? `<span class="mono">${escapeHtml(a.active_household_code)}</span>` : "<span class='muted'>Trống</span>"}</td>
              <td>${renderBadge(a.status)}</td>
              <td>
                <div class="row-actions">
                  ${isAdmin ? `<button type="button" class="btn btn-outline btn-sm" data-apt-edit="${a.id}">Sửa</button>` : ""}
                  ${isAdmin ? `<button type="button" class="btn btn-danger btn-sm" data-apt-del="${a.id}" data-apt-num="${escapeHtml(a.apartment_number)}">Ngừng</button>` : ""}
                </div>
              </td>
            </tr>`
              )
              .join("")
          : renderEmptyTableRow({
              colSpan: 6,
              stateName: "apartments",
              emptyMessage: "Chưa có căn hộ nào trong hệ thống.",
              filteredEmptyMessage: "Không tìm thấy căn hộ phù hợp với từ khóa hoặc bộ lọc.",
              hasFilters,
              onClearFilters: clearApartmentFilters,
            });

        const clearBtn = tbody.querySelector('[data-clear-filters="apartments"]');
        if (clearBtn) clearBtn.onclick = clearApartmentFilters;

        tbody.querySelectorAll("[data-apt-edit]").forEach((btn) => {
          btn.onclick = () => openApartmentModal(aptById.get(btn.dataset.aptEdit) || null, loadApts);
        });
        tbody.querySelectorAll("[data-apt-del]").forEach((btn) => {
          btn.onclick = async () => {
            const ok = await openConfirm({
              title: "Ngừng sử dụng căn hộ",
              message: `Xác nhận ngừng sử dụng hoặc xóa căn hộ <strong>${escapeHtml(btn.dataset.aptNum)}</strong>?`,
              danger: true,
            });
            if (!ok) return;
            try {
              const out = await apiRequest(`/api/apartments/${btn.dataset.aptDel}`, { method: "DELETE" });
              showToast(out.message, "success");
              loadApts();
            } catch (err) {
              if (err && err.status === 401) return;
              showToast(err.message, "error");
            }
          };
        });

        renderPagination(paginationEl, {
          page: res.page,
          pageSize: res.page_size,
          total: res.total,
          onPageChange: (p) => {
            viewState.apt.page = p;
            loadApts();
          },
        });
      } catch (err) {
        if (reqId !== requestSeq.apt || viewState.tab !== "apartments" || !document.getElementById("apt-tbody")) return;
        if (err && err.status === 401) return;
        tbody.innerHTML = `<tr data-error-state="apartments"><td colspan="6" class="empty-state">Không thể tải danh sách căn hộ.</td></tr>`;
        paginationEl.innerHTML = "";
        renderInlineErrorBanner(errorEl, err, {
          title: "Không thể tải danh sách căn hộ",
          fallbackMessage: "Đã xảy ra lỗi khi tải dữ liệu căn hộ.",
          retryId: "apt-retry-btn",
          onRetry: loadApts,
        });
      }
    }

    bindSearchInput(searchInput, (val) => {
      viewState.apt.keyword = val;
      viewState.apt.page = 1;
      loadApts();
    });
    statusSelect.addEventListener("change", (e) => {
      viewState.apt.status = e.target.value;
      viewState.apt.page = 1;
      loadApts();
    });
    const addBtn = document.getElementById("apt-add-btn");
    if (addBtn) addBtn.onclick = () => openApartmentModal(null, loadApts);

    await loadApts();
  }

  function openApartmentModal(apt, onSaved = null) {
    openModal({
      title: apt ? `Sửa căn hộ ${apt.apartment_number}` : "Thêm căn hộ mới",
      bodyHtml: `
        <form id="apt-modal-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="banner banner-info">Lưu ý: Thay đổi diện tích căn hộ chỉ áp dụng cho các kỳ thu phí phát hành mới, không làm thay đổi hóa đơn cũ (UC005).</div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Số căn hộ <span class="req">*</span></label>
              <input name="apartment_number" type="text" value="${escapeHtml(apt?.apartment_number || "")}" placeholder="Ví dụ: 1506" required />
              <span class="field-error" data-error-for="apartment_number"></span>
            </div>
            <div class="form-group">
              <label>Tầng (1–30) <span class="req">*</span></label>
              <input name="floor" type="number" min="1" max="30" value="${apt?.floor || ""}" required />
              <span class="field-error" data-error-for="floor"></span>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Diện tích (m²) <span class="req">*</span></label>
              <input name="area" type="number" step="0.01" min="1" value="${apt?.area || ""}" placeholder="85.50" required />
              <span class="field-error" data-error-for="area"></span>
            </div>
            <div class="form-group">
              <label>Trạng thái</label>
              <select name="status">
                <option value="VACANT" ${apt?.status === "VACANT" ? "selected" : ""}>Còn trống</option>
                <option value="OCCUPIED" ${apt?.status === "OCCUPIED" ? "selected" : ""}>Đang ở</option>
                <option value="INACTIVE" ${apt?.status === "INACTIVE" ? "selected" : ""}>Ngừng sử dụng</option>
              </select>
            </div>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="apt-cancel-btn">Hủy</button>
        <button type="submit" form="apt-modal-form" class="btn btn-primary">${apt ? "Lưu thay đổi" : "Thêm căn hộ"}</button>
      `,
    });
    document.getElementById("apt-cancel-btn").onclick = closeModal;
    const form = document.getElementById("apt-modal-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const payload = {
          apartment_number: form.apartment_number.value,
          floor: form.floor.value,
          area: form.area.value,
          status: form.status.value,
        };
        if (apt) {
          await apiRequest(`/api/apartments/${apt.id}`, { method: "PUT", body: payload });
        } else {
          await apiRequest("/api/apartments", { method: "POST", body: payload });
        }
        closeModal();
        showToast("Đã lưu thông tin căn hộ.", "success");
        if (typeof onSaved === "function") onSaved();
        else renderApartmentsTab();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      }
    };
  }

  // --- TAB 3: NHÂN KHẨU ---
  async function renderResidentsTab() {
    tabContent.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:240px;">
              <label for="res-search">Tìm nhân khẩu (Tên, CCCD, Mã hộ)</label>
              <input type="text" id="res-search" value="${escapeHtml(viewState.res.keyword)}" placeholder="Nhập họ tên, số CCCD, căn hộ..." />
            </div>
            <div class="form-group" style="min-width:160px;">
              <label for="res-status">Tình trạng cư trú</label>
              <select id="res-status">
                <option value="">Tất cả</option>
                <option value="THUONG_TRU" ${viewState.res.status === "THUONG_TRU" ? "selected" : ""}>Thường trú</option>
                <option value="TAM_TRU" ${viewState.res.status === "TAM_TRU" ? "selected" : ""}>Tạm trú</option>
                <option value="TAM_VANG" ${viewState.res.status === "TAM_VANG" ? "selected" : ""}>Tạm vắng</option>
                <option value="CHUYEN_DI" ${viewState.res.status === "CHUYEN_DI" ? "selected" : ""}>Chuyển đi</option>
              </select>
            </div>
          </div>
          <div class="toolbar-actions">
            ${isAdmin ? `<button type="button" class="btn btn-primary" id="res-add-btn">+ Thêm nhân khẩu</button>` : ""}
          </div>
        </div>
        <div id="res-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Họ và tên</th>
                <th>Hộ / Căn hộ</th>
                <th>Ngày sinh</th>
                <th>Giới tính</th>
                <th>${isAdmin ? "Số CCCD" : "Số CCCD (đã ẩn)"}</th>
                <th>Quan hệ</th>
                <th>Trạng thái</th>
                ${isAdmin ? `<th style="text-align:right;">Thao tác</th>` : ""}
              </tr>
            </thead>
            <tbody id="res-tbody"></tbody>
          </table>
        </div>
        <div class="pagination" id="res-pagination"></div>
      </div>
    `;

    const searchInput = document.getElementById("res-search");
    const statusSelect = document.getElementById("res-status");
    const errorEl = document.getElementById("res-error");
    const tbody = document.getElementById("res-tbody");
    const paginationEl = document.getElementById("res-pagination");
    const colSpan = isAdmin ? 8 : 7;

    function clearResidentFilters() {
      viewState.res.keyword = "";
      viewState.res.status = "";
      viewState.res.page = 1;
      searchInput.value = "";
      statusSelect.value = "";
      loadResidents();
    }

    async function loadResidents() {
      if (viewState.tab !== "residents" || !document.getElementById("res-tbody")) return;
      const reqId = ++requestSeq.res;
      clearInlineErrorBanner(errorEl);
      tbody.innerHTML = `<tr data-loading-state="residents"><td colspan="${colSpan}" class="empty-state">Đang tải danh sách nhân khẩu...</td></tr>`;

      try {
        const res = await apiRequest(`/api/residents${buildQuery({ ...viewState.res, page_size: 12 })}`);
        if (reqId !== requestSeq.res || viewState.tab !== "residents" || !document.getElementById("res-tbody")) return;

        if (res.total > 0 && res.items.length === 0 && viewState.res.page > 1) {
          viewState.res.page = Math.max(1, Math.ceil(res.total / res.page_size));
          await loadResidents();
          return;
        }

        const residentById = new Map(res.items.map((r) => [String(r.id), r]));
        const hasFilters = Boolean(viewState.res.keyword.trim() || viewState.res.status);
        tbody.innerHTML = res.items.length
          ? res.items
              .map(
                (r) => `
            <tr>
              <td class="fw-600">${escapeHtml(r.full_name)}</td>
              <td>${escapeHtml(r.household_code)} (Căn ${escapeHtml(r.apartment_number)})</td>
              <td>${formatDate(r.date_of_birth)}</td>
              <td>${escapeHtml(r.gender || "—")}</td>
              <td class="mono">${escapeHtml(r.id_number || "—")}</td>
              <td>${escapeHtml(r.relationship || "—")}</td>
              <td>${renderBadge(r.status)}</td>
              ${
                isAdmin
                  ? `<td>
                      <div class="row-actions">
                        <button type="button" class="btn btn-outline btn-sm" data-res-edit="${r.id}">Sửa</button>
                        <button type="button" class="btn btn-danger btn-sm" data-res-del="${r.id}" data-res-name="${escapeHtml(r.full_name)}">Ngừng</button>
                      </div>
                    </td>`
                  : ""
              }
            </tr>`
              )
              .join("")
          : renderEmptyTableRow({
              colSpan,
              stateName: "residents",
              emptyMessage: "Chưa có nhân khẩu nào trong hệ thống.",
              filteredEmptyMessage: "Không tìm thấy nhân khẩu phù hợp với từ khóa hoặc bộ lọc.",
              hasFilters,
              onClearFilters: clearResidentFilters,
            });

        const clearBtn = tbody.querySelector('[data-clear-filters="residents"]');
        if (clearBtn) clearBtn.onclick = clearResidentFilters;

        tbody.querySelectorAll("[data-res-edit]").forEach((btn) => {
          btn.onclick = () => openResidentModal(residentById.get(btn.dataset.resEdit) || null, loadResidents);
        });
        tbody.querySelectorAll("[data-res-del]").forEach((btn) => {
          btn.onclick = async () => {
            const ok = await openConfirm({
              title: "Ngừng cư trú nhân khẩu",
              message: `Xác nhận ngừng cư trú / xóa hồ sơ của <strong>${escapeHtml(btn.dataset.resName)}</strong>?`,
              danger: true,
            });
            if (!ok) return;
            try {
              const out = await apiRequest(`/api/residents/${btn.dataset.resDel}`, { method: "DELETE" });
              showToast(out.message, "success");
              loadResidents();
            } catch (err) {
              if (err && err.status === 401) return;
              showToast(err.message, "error");
            }
          };
        });

        renderPagination(paginationEl, {
          page: res.page,
          pageSize: res.page_size,
          total: res.total,
          onPageChange: (p) => {
            viewState.res.page = p;
            loadResidents();
          },
        });
      } catch (err) {
        if (reqId !== requestSeq.res || viewState.tab !== "residents" || !document.getElementById("res-tbody")) return;
        if (err && err.status === 401) return;
        tbody.innerHTML = `<tr data-error-state="residents"><td colspan="${colSpan}" class="empty-state">Không thể tải danh sách nhân khẩu.</td></tr>`;
        paginationEl.innerHTML = "";
        renderInlineErrorBanner(errorEl, err, {
          title: "Không thể tải danh sách nhân khẩu",
          fallbackMessage: "Đã xảy ra lỗi khi tải dữ liệu nhân khẩu.",
          retryId: "res-retry-btn",
          onRetry: loadResidents,
        });
      }
    }

    bindSearchInput(searchInput, (val) => {
      viewState.res.keyword = val;
      viewState.res.page = 1;
      loadResidents();
    });
    statusSelect.addEventListener("change", (e) => {
      viewState.res.status = e.target.value;
      viewState.res.page = 1;
      loadResidents();
    });
    const addBtn = document.getElementById("res-add-btn");
    if (addBtn) addBtn.onclick = () => openResidentModal(null, loadResidents);

    await loadResidents();
  }

  async function openResidentModal(res, onSaved = null) {
    let hhs;
    try {
      hhs = await apiRequest("/api/households?status=ACTIVE&page_size=200");
    } catch (err) {
      if (err && err.status === 401) return;
      showToast(err.message || "Không thể tải danh sách hộ gia đình.", "error");
      return;
    }

    const hhOpts = hhs.items
      .map(
        (h) =>
          `<option value="${h.id}" ${res && res.household_id === h.id ? "selected" : ""}>${escapeHtml(h.household_code)} (Căn ${escapeHtml(h.apartment_number)})</option>`
      )
      .join("");

    openModal({
      title: res ? `Cập nhật nhân khẩu: ${res.full_name}` : "Thêm nhân khẩu mới",
      bodyHtml: `
        <form id="res-modal-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Họ và tên <span class="req">*</span></label>
              <input name="full_name" type="text" value="${escapeHtml(res?.full_name || "")}" required />
              <span class="field-error" data-error-for="full_name"></span>
            </div>
            <div class="form-group">
              <label>Hộ gia đình <span class="req">*</span></label>
              <select name="household_id">${hhOpts}</select>
              <span class="field-error" data-error-for="household_id"></span>
            </div>
          </div>
          <div class="form-grid-3">
            <div class="form-group">
              <label>Ngày sinh <span class="req">*</span></label>
              <input name="date_of_birth" type="date" value="${escapeHtml(res?.date_of_birth || "")}" required />
              <span class="field-error" data-error-for="date_of_birth"></span>
            </div>
            <div class="form-group">
              <label>Giới tính</label>
              <select name="gender">
                <option value="Nam" ${res?.gender === "Nam" ? "selected" : ""}>Nam</option>
                <option value="Nữ" ${res?.gender === "Nữ" ? "selected" : ""}>Nữ</option>
              </select>
            </div>
            <div class="form-group">
              <label>Số CCCD (12 số, bắt buộc ≥14 tuổi)</label>
              <input name="id_number" type="text" maxlength="12" value="${escapeHtml(res?.id_number || "")}" placeholder="001095012345" />
              <span class="field-error" data-error-for="id_number"></span>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Quan hệ với chủ hộ <span class="req">*</span></label>
              <input name="relationship" type="text" value="${escapeHtml(res?.relationship || "")}" placeholder="Chủ hộ / Vợ / Con / Khách tạm trú..." required />
              <span class="field-error" data-error-for="relationship"></span>
            </div>
            <div class="form-group">
              <label>Tình trạng cư trú</label>
              <select name="status">
                <option value="THUONG_TRU" ${res?.status === "THUONG_TRU" ? "selected" : ""}>Thường trú</option>
                <option value="TAM_TRU" ${res?.status === "TAM_TRU" ? "selected" : ""}>Tạm trú</option>
                <option value="TAM_VANG" ${res?.status === "TAM_VANG" ? "selected" : ""}>Tạm vắng</option>
                <option value="CHUYEN_DI" ${res?.status === "CHUYEN_DI" ? "selected" : ""}>Chuyển đi</option>
              </select>
            </div>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="res-cancel-btn">Hủy</button>
        <button type="submit" form="res-modal-form" class="btn btn-primary">${res ? "Lưu thay đổi" : "Thêm nhân khẩu"}</button>
      `,
    });
    document.getElementById("res-cancel-btn").onclick = closeModal;
    const form = document.getElementById("res-modal-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const payload = {
          full_name: form.full_name.value,
          household_id: form.household_id.value,
          date_of_birth: form.date_of_birth.value,
          gender: form.gender.value,
          id_number: form.id_number.value,
          relationship: form.relationship.value,
          status: form.status.value,
        };
        if (res) {
          await apiRequest(`/api/residents/${res.id}`, { method: "PUT", body: payload });
        } else {
          await apiRequest("/api/residents", { method: "POST", body: payload });
        }
        closeModal();
        showToast("Đã lưu hồ sơ nhân khẩu.", "success");
        if (typeof onSaved === "function") onSaved();
        else renderResidentsTab();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      }
    };
  }

  // --- TAB 4: TẠM TRÚ / TẠM VẮNG ---
  async function renderRecordsTab() {
    tabContent.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:220px;">
              <label for="rec-search">Tìm theo tên nhân khẩu / mã hộ / lý do</label>
              <input type="text" id="rec-search" value="${escapeHtml(viewState.rec.keyword)}" placeholder="Nhập từ khóa..." />
            </div>
            <div class="form-group" style="min-width:170px;">
              <label for="rec-type">Loại biến động</label>
              <select id="rec-type">
                <option value="">Tất cả</option>
                <option value="TAM_TRU" ${viewState.rec.type === "TAM_TRU" ? "selected" : ""}>Tạm trú</option>
                <option value="TAM_VANG" ${viewState.rec.type === "TAM_VANG" ? "selected" : ""}>Tạm vắng</option>
                <option value="CHUYEN_DEN" ${viewState.rec.type === "CHUYEN_DEN" ? "selected" : ""}>Chuyển đến</option>
                <option value="CHUYEN_DI" ${viewState.rec.type === "CHUYEN_DI" ? "selected" : ""}>Chuyển đi</option>
                <option value="THAY_DOI" ${viewState.rec.type === "THAY_DOI" ? "selected" : ""}>Thay đổi hồ sơ</option>
              </select>
            </div>
            <div class="form-group" style="min-width:170px;">
              <label for="rec-validity">Hiệu lực hồ sơ</label>
              <select id="rec-validity">
                <option value="">Tất cả</option>
                <option value="ACTIVE" ${viewState.rec.validity === "ACTIVE" ? "selected" : ""}>Đang hiệu lực</option>
                <option value="EXPIRING_SOON" ${viewState.rec.validity === "EXPIRING_SOON" ? "selected" : ""}>Sắp hết hạn (≤ 7 ngày)</option>
                <option value="EXPIRED" ${viewState.rec.validity === "EXPIRED" ? "selected" : ""}>Hết hạn / Kết thúc sớm</option>
              </select>
            </div>
          </div>
          <div class="toolbar-actions">
            ${isAdmin ? `<button type="button" class="btn btn-primary" id="rec-add-btn">+ Đăng ký Tạm trú / Tạm vắng</button>` : ""}
          </div>
        </div>
        <div id="rec-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Nhân khẩu</th>
                <th>Hộ / Căn hộ</th>
                <th>Loại hồ sơ</th>
                <th>Từ ngày – Đến ngày</th>
                <th>Địa chỉ tạm trú / nơi đến</th>
                <th>Hiệu lực</th>
                <th>Lý do / Ghi chú</th>
                ${isAdmin ? `<th style="text-align:right;">Thao tác</th>` : ""}
              </tr>
            </thead>
            <tbody id="rec-tbody"></tbody>
          </table>
        </div>
        <div class="pagination" id="rec-pagination"></div>
      </div>
    `;

    const searchInput = document.getElementById("rec-search");
    const typeSelect = document.getElementById("rec-type");
    const validitySelect = document.getElementById("rec-validity");
    const errorEl = document.getElementById("rec-error");
    const tbody = document.getElementById("rec-tbody");
    const paginationEl = document.getElementById("rec-pagination");
    const colSpan = isAdmin ? 8 : 7;

    function clearRecordFilters() {
      viewState.rec.keyword = "";
      viewState.rec.type = "";
      viewState.rec.validity = "";
      viewState.rec.page = 1;
      searchInput.value = "";
      typeSelect.value = "";
      validitySelect.value = "";
      loadRecs();
    }

    async function loadRecs() {
      if (viewState.tab !== "records" || !document.getElementById("rec-tbody")) return;
      const reqId = ++requestSeq.rec;
      clearInlineErrorBanner(errorEl);
      tbody.innerHTML = `<tr data-loading-state="records"><td colspan="${colSpan}" class="empty-state">Đang tải hồ sơ tạm trú / tạm vắng...</td></tr>`;

      try {
        const res = await apiRequest(`/api/residence-records${buildQuery({ ...viewState.rec, page_size: 12 })}`);
        if (reqId !== requestSeq.rec || viewState.tab !== "records" || !document.getElementById("rec-tbody")) return;

        if (res.total > 0 && res.items.length === 0 && viewState.rec.page > 1) {
          viewState.rec.page = Math.max(1, Math.ceil(res.total / res.page_size));
          await loadRecs();
          return;
        }

        const recById = new Map(res.items.map((rec) => [String(rec.id), rec]));
        const hasFilters = Boolean(viewState.rec.keyword.trim() || viewState.rec.type || viewState.rec.validity);
        tbody.innerHTML = res.items.length
          ? res.items
              .map(
                (rec) => `
            <tr>
              <td class="fw-600">${escapeHtml(rec.resident_name)}</td>
              <td>${escapeHtml(rec.household_code)} (Căn ${escapeHtml(rec.apartment_number)})</td>
              <td>${renderBadge(rec.type)}</td>
              <td>${formatDate(rec.from_date)} – ${formatDate(rec.to_date)}</td>
              <td>${escapeHtml(rec.address || "—")}</td>
              <td>${renderBadge(rec.validity_state || rec.status)}</td>
              <td>${escapeHtml(rec.reason || "—")}</td>
              ${
                isAdmin
                  ? `<td>
                      <div class="row-actions">
                        ${
                          (rec.type === "TAM_TRU" || rec.type === "TAM_VANG") && rec.status !== "ENDED_EARLY"
                            ? `<button type="button" class="btn btn-outline btn-sm" data-rec-ext="${rec.id}">Gia hạn</button>
                               <button type="button" class="btn btn-danger btn-sm" data-rec-end="${rec.id}">Kết thúc sớm</button>`
                            : "—"
                        }
                      </div>
                    </td>`
                  : ""
              }
            </tr>`
              )
              .join("")
          : renderEmptyTableRow({
              colSpan,
              stateName: "records",
              emptyMessage: "Chưa có hồ sơ biến động cư trú.",
              filteredEmptyMessage: "Không tìm thấy hồ sơ cư trú phù hợp với từ khóa hoặc bộ lọc.",
              hasFilters,
              onClearFilters: clearRecordFilters,
            });

        const clearBtn = tbody.querySelector('[data-clear-filters="records"]');
        if (clearBtn) clearBtn.onclick = clearRecordFilters;

        tbody.querySelectorAll("[data-rec-ext]").forEach((btn) => {
          btn.onclick = () => openManageRecordModal(recById.get(btn.dataset.recExt), "EXTEND", loadRecs);
        });
        tbody.querySelectorAll("[data-rec-end]").forEach((btn) => {
          btn.onclick = () => openManageRecordModal(recById.get(btn.dataset.recEnd), "END_EARLY", loadRecs);
        });

        renderPagination(paginationEl, {
          page: res.page,
          pageSize: res.page_size,
          total: res.total,
          onPageChange: (p) => {
            viewState.rec.page = p;
            loadRecs();
          },
        });
      } catch (err) {
        if (reqId !== requestSeq.rec || viewState.tab !== "records" || !document.getElementById("rec-tbody")) return;
        if (err && err.status === 401) return;
        tbody.innerHTML = `<tr data-error-state="records"><td colspan="${colSpan}" class="empty-state">Không thể tải hồ sơ biến động cư trú.</td></tr>`;
        paginationEl.innerHTML = "";
        renderInlineErrorBanner(errorEl, err, {
          title: "Không thể tải hồ sơ tạm trú / tạm vắng",
          fallbackMessage: "Đã xảy ra lỗi khi tải dữ liệu cư trú.",
          retryId: "rec-retry-btn",
          onRetry: loadRecs,
        });
      }
    }

    bindSearchInput(searchInput, (val) => {
      viewState.rec.keyword = val;
      viewState.rec.page = 1;
      loadRecs();
    });
    typeSelect.addEventListener("change", (e) => {
      viewState.rec.type = e.target.value;
      viewState.rec.page = 1;
      loadRecs();
    });
    validitySelect.addEventListener("change", (e) => {
      viewState.rec.validity = e.target.value;
      viewState.rec.page = 1;
      loadRecs();
    });
    const addBtn = document.getElementById("rec-add-btn");
    if (addBtn) addBtn.onclick = () => openRecordModal(loadRecs);

    await loadRecs();
  }

  function openManageRecordModal(rec, action, onSaved) {
    if (!rec) return;
    const isExtend = action === "EXTEND";
    openModal({
      title: isExtend ? `Gia hạn hồ sơ — ${rec.resident_name}` : `Kết thúc sớm hồ sơ — ${rec.resident_name}`,
      bodyHtml: `
        <form id="rec-manage-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>${isExtend ? "Ngày hết hạn mới" : "Ngày kết thúc thực tế"} <span class="req">*</span></label>
            <input name="to_date" type="date" value="${escapeHtml(isExtend ? rec.to_date || "" : new Date().toISOString().slice(0, 10))}" required />
            <span class="field-error" data-error-for="to_date"></span>
          </div>
          <div class="form-group">
            <label>Địa chỉ tạm trú / nơi đến</label>
            <input name="address" type="text" value="${escapeHtml(rec.address || "")}" />
          </div>
          <div class="form-group">
            <label>Lý do ${isExtend ? "gia hạn" : "kết thúc sớm"}</label>
            <textarea name="reason" rows="2" placeholder="Ghi chú lưu lịch sử..."></textarea>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="recm-cancel">Hủy</button>
        <button type="submit" form="rec-manage-form" class="btn ${isExtend ? "btn-primary" : "btn-danger"}">${isExtend ? "Xác nhận gia hạn" : "Xác nhận kết thúc sớm"}</button>
      `,
    });
    document.getElementById("recm-cancel").onclick = closeModal;
    const form = document.getElementById("rec-manage-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        await apiRequest(`/api/residence-records/${rec.id}`, {
          method: "PUT",
          body: {
            action,
            to_date: form.to_date.value,
            address: form.address.value,
            reason: form.reason.value,
          },
        });
        closeModal();
        showToast(isExtend ? "Đã gia hạn hồ sơ cư trú." : "Đã kết thúc sớm hồ sơ cư trú.", "success");
        onSaved();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      }
    };
  }

  async function openRecordModal(onSaved) {
    let resList;
    try {
      resList = await apiRequest("/api/residents?page_size=200");
    } catch (err) {
      if (err && err.status === 401) return;
      showToast(err.message || "Không thể tải danh sách nhân khẩu.", "error");
      return;
    }

    const opts = resList.items
      .map((r) => `<option value="${r.id}">${escapeHtml(r.full_name)} — ${escapeHtml(r.household_code)} (Căn ${escapeHtml(r.apartment_number)})</option>`)
      .join("");
    openModal({
      title: "Đăng ký Tạm trú / Tạm vắng / Biến động cư trú",
      bodyHtml: `
        <form id="rec-modal-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="banner banner-info">Lưu ý: Hồ sơ tạm trú/tạm vắng phục vụ quản lý nội bộ chung cư (không thay thế thủ tục hành chính công an).</div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Nhân khẩu <span class="req">*</span></label>
              <select name="resident_id">${opts}</select>
              <span class="field-error" data-error-for="resident_id"></span>
            </div>
            <div class="form-group">
              <label>Loại biến động <span class="req">*</span></label>
              <select name="type">
                <option value="TAM_TRU">Tạm trú</option>
                <option value="TAM_VANG">Tạm vắng</option>
                <option value="CHUYEN_DEN">Chuyển đến (Thường trú)</option>
                <option value="CHUYEN_DI">Chuyển đi</option>
              </select>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Từ ngày <span class="req">*</span></label>
              <input name="from_date" type="date" required />
              <span class="field-error" data-error-for="from_date"></span>
            </div>
            <div class="form-group">
              <label>Đến ngày (bắt buộc với Tạm trú/Tạm vắng)</label>
              <input name="to_date" type="date" />
              <span class="field-error" data-error-for="to_date"></span>
            </div>
          </div>
          <div class="form-group">
            <label>Địa chỉ tạm trú / nơi đến</label>
            <input name="address" type="text" placeholder="Ví dụ: Căn 1202 BlueMoon hoặc nơi chuyển đến..." />
          </div>
          <div class="form-group">
            <label>Lý do / Ghi chú</label>
            <textarea name="reason" rows="2" placeholder="Ví dụ: Em trai đến lưu trú công tác..."></textarea>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="rec-cancel-btn">Hủy</button>
        <button type="submit" form="rec-modal-form" class="btn btn-primary">Lưu hồ sơ</button>
      `,
    });
    document.getElementById("rec-cancel-btn").onclick = closeModal;
    const form = document.getElementById("rec-modal-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        await apiRequest("/api/residence-records", {
          method: "POST",
          body: {
            resident_id: form.resident_id.value,
            type: form.type.value,
            from_date: form.from_date.value,
            to_date: form.to_date.value,
            address: form.address.value,
            reason: form.reason.value,
          },
        });
        closeModal();
        showToast("Đã ghi nhận hồ sơ cư trú.", "success");
        onSaved();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      }
    };
  }

  // --- TAB 5: NHẬP CSV CHUẨN HÓA (UC007) ---
  async function renderImportTab() {
    tabContent.innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Nhập dữ liệu hàng loạt từ tệp CSV</h3>
              <p class="card-subtitle">Kiểm tra cấu trúc, phát hiện dòng lỗi và nhập nguyên tử theo UC007</p>
            </div>
          </div>
          <form id="csv-import-form" class="form-stack">
            <div class="form-alert" hidden></div>
            <div class="form-grid-2">
              <div class="form-group">
                <label>Loại dữ liệu nhập</label>
                <select name="data_type" id="imp-type">
                  <option value="APARTMENT">Danh sách Căn hộ</option>
                  <option value="HOUSEHOLD">Danh sách Hộ gia đình</option>
                  <option value="RESIDENT">Danh sách Nhân khẩu</option>
                </select>
              </div>
              <div class="form-group">
                <label>Tải biểu mẫu chuẩn (CSV / Excel)</label>
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                  <button type="button" class="btn btn-outline" id="imp-dl-tpl">Tải mẫu CSV</button>
                  <button type="button" class="btn btn-outline" id="imp-dl-xlsx">Tải mẫu Excel (.xlsx)</button>
                </div>
              </div>
            </div>
            <div class="form-group">
              <label>Chọn tệp CSV hoặc Excel (.xlsx) từ máy tính</label>
              <input type="file" id="imp-file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" />
            </div>
            <div class="form-group">
              <label>Hoặc dán nội dung CSV vào đây</label>
              <textarea name="csv_text" id="imp-text" rows="6" class="mono" placeholder="apartment_number,floor,area,status&#10;1701,17,82.50,VACANT"></textarea>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button type="button" class="btn btn-outline" id="imp-preview-btn">1. Kiểm tra &amp; Xem trước</button>
              <button type="button" class="btn btn-primary" id="imp-confirm-btn" disabled>2. Xác nhận nhập dòng hợp lệ</button>
            </div>
          </form>
          <div id="imp-preview-result" style="margin-top:14px;"></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Lịch sử nhập liệu gần đây</h3>
              <p class="card-subtitle">Truy vết người thực hiện và tỷ lệ hợp lệ/lỗi</p>
            </div>
          </div>
          <div id="imp-history-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Loại</th><th>Tệp</th><th class="num">Hợp lệ</th><th class="num">Lỗi</th><th>Người nhập</th><th>Thời gian</th></tr></thead>
              <tbody id="imp-history-tbody"></tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    const historyErrorEl = document.getElementById("imp-history-error");
    const historyTbody = document.getElementById("imp-history-tbody");

    async function loadImportHistories() {
      if (viewState.tab !== "import" || !document.getElementById("imp-history-tbody")) return;
      const reqId = ++requestSeq.imp;
      clearInlineErrorBanner(historyErrorEl);
      historyTbody.innerHTML = `<tr data-loading-state="import-histories"><td colspan="6" class="empty-state">Đang tải lịch sử nhập liệu...</td></tr>`;
      try {
        const histories = await apiRequest("/api/import/histories");
        if (reqId !== requestSeq.imp || viewState.tab !== "import" || !document.getElementById("imp-history-tbody")) return;
        historyTbody.innerHTML = histories.items.length
          ? histories.items
              .map(
                (h) => `<tr>
                  <td>${escapeHtml(h.data_type)}</td>
                  <td class="mono">${escapeHtml(h.file_name)}</td>
                  <td class="num text-success fw-600">${h.valid_rows}</td>
                  <td class="num text-danger fw-600">${h.error_rows}</td>
                  <td>${escapeHtml(h.imported_by_name || h.imported_by_username)}</td>
                  <td>${escapeHtml(h.created_at)}</td>
                </tr>`
              )
              .join("")
          : `<tr data-empty-state="import-histories"><td colspan="6" class="empty-state">Chưa có lần nhập liệu nào.</td></tr>`;
      } catch (err) {
        if (reqId !== requestSeq.imp || viewState.tab !== "import" || !document.getElementById("imp-history-tbody")) return;
        if (err && err.status === 401) return;
        historyTbody.innerHTML = `<tr data-error-state="import-histories"><td colspan="6" class="empty-state">Không thể tải lịch sử nhập liệu.</td></tr>`;
        renderInlineErrorBanner(historyErrorEl, err, {
          title: "Không thể tải lịch sử nhập liệu",
          fallbackMessage: "Đã xảy ra lỗi khi tải lịch sử nhập liệu.",
          retryId: "imp-history-retry-btn",
          onRetry: loadImportHistories,
        });
      }
    }

    let selectedFileName = "nhap_du_lieu.csv";
    let selectedXlsxBase64 = null;
    let lastImportResult = null;
    let isSubmittingImport = false;
    const typeSelect = document.getElementById("imp-type");
    const fileInput = document.getElementById("imp-file");
    const textInput = document.getElementById("imp-text");
    const previewBtn = document.getElementById("imp-preview-btn");
    const confirmBtn = document.getElementById("imp-confirm-btn");
    const resBox = document.getElementById("imp-preview-result");
    const form = document.getElementById("csv-import-form");

    function renderImportResult(res, { phase = "preview", message = "" } = {}) {
      if (!res) {
        resBox.innerHTML = "";
        return;
      }
      const totalRows = Number(res.total_rows || 0);
      const validCount = Number(res.valid_count || 0);
      const errorCount = Number(res.error_count || 0);
      const errors = Array.isArray(res.errors) ? res.errors : [];
      const bannerClass =
        phase === "error"
          ? "banner-danger"
          : errorCount > 0
            ? "banner-warning"
            : "banner-success";
      const heading =
        phase === "confirmed"
          ? message || `Đã nhập thành công ${validCount} bản ghi.`
          : phase === "error"
            ? message || "Không thể nhập dữ liệu vào hệ thống."
            : "Kết quả kiểm tra xem trước";
      const guidance =
        phase === "confirmed"
          ? errorCount > 0
            ? "Các dòng lỗi bên dưới KHÔNG được nhập vào hệ thống và được giữ lại để bạn đối chiếu, chỉnh sửa."
            : "Tất cả dòng dữ liệu hợp lệ đã được lưu thành công."
          : phase === "error"
            ? "Chưa có dữ liệu nào được ghi vào hệ thống. Vui lòng sửa các dòng lỗi rồi kiểm tra lại."
            : errorCount > 0
              ? validCount > 0
                ? "Các dòng lỗi bên dưới sẽ bị bỏ qua khi bạn xác nhận nhập các dòng hợp lệ."
                : "Không có dòng hợp lệ nào để nhập. Vui lòng sửa các dòng lỗi bên dưới."
              : "Tất cả dòng dữ liệu đều hợp lệ và sẵn sàng nhập.";

      resBox.innerHTML = `
        <div class="banner ${bannerClass}" data-import-state="${escapeHtml(phase)}" data-valid-count="${validCount}" data-error-count="${errorCount}">
          <div><strong>${escapeHtml(heading)}</strong></div>
          <div style="margin-top:4px;">
            Tổng số dòng: <strong>${totalRows}</strong> •
            Hợp lệ: <strong class="text-success">${validCount}</strong> •
            Dòng lỗi: <strong class="text-danger">${errorCount}</strong>
          </div>
          <div style="margin-top:4px;font-size:13px;">${escapeHtml(guidance)}</div>
        </div>
        ${
          errors.length
            ? `<div class="table-wrap" style="margin-top:8px;" data-import-errors>
                <table>
                  <thead><tr><th>Dòng</th><th>Chi tiết lỗi</th></tr></thead>
                  <tbody>${errors
                    .map(
                      (er) =>
                        `<tr><td class="num fw-600">${escapeHtml(er.line)}</td><td class="text-danger">${escapeHtml(er.error)}</td></tr>`
                    )
                    .join("")}</tbody>
                </table>
              </div>`
            : ""
        }
      `;
    }

    function resetImportPreview() {
      lastImportResult = null;
      confirmBtn.disabled = true;
      resBox.innerHTML = "";
      clearFormErrors(form);
    }

    form.onsubmit = (e) => e.preventDefault();

    document.getElementById("imp-dl-tpl").onclick = () => {
      downloadFile(`/api/import/template/${typeSelect.value}?format=csv`);
    };
    document.getElementById("imp-dl-xlsx").onclick = () => {
      downloadFile(`/api/import/template/${typeSelect.value}?format=xlsx`);
    };
    typeSelect.addEventListener("change", () => {
      resetImportPreview();
    });
    textInput.addEventListener("input", () => {
      if (selectedXlsxBase64) {
        selectedXlsxBase64 = null;
        if (selectedFileName.toLowerCase().endsWith(".xlsx")) {
          selectedFileName = "nhap_du_lieu.csv";
          fileInput.value = "";
        }
      }
      resetImportPreview();
    });
    fileInput.addEventListener("change", async (e) => {
      const f = e.target.files[0];
      if (!f) {
        selectedFileName = "nhap_du_lieu.csv";
        selectedXlsxBase64 = null;
        textInput.value = "";
        resetImportPreview();
        return;
      }
      resetImportPreview();
      try {
        selectedFileName = f.name;
        if (f.name.toLowerCase().endsWith(".xlsx")) {
          const buf = await f.arrayBuffer();
          const bytes = new Uint8Array(buf);
          let bin = "";
          for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
          selectedXlsxBase64 = btoa(bin);
          textInput.value = `[Đã chọn tệp Excel: ${f.name} (${bytes.length} bytes)]`;
        } else {
          selectedXlsxBase64 = null;
          textInput.value = await f.text();
        }
      } catch (err) {
        selectedFileName = "nhap_du_lieu.csv";
        selectedXlsxBase64 = null;
        showFormError(form, err?.message || "Không thể đọc tệp đã chọn.");
      }
    });

    previewBtn.onclick = async () => {
      if (isSubmittingImport) return;
      clearFormErrors(form);
      isSubmittingImport = true;
      previewBtn.disabled = true;
      previewBtn.textContent = "Đang kiểm tra...";
      confirmBtn.disabled = true;
      try {
        const res = await apiRequest("/api/import/preview", {
          method: "POST",
          body: {
            data_type: form.data_type.value,
            csv_text: selectedXlsxBase64 ? "" : form.csv_text.value,
            xlsx_base64: selectedXlsxBase64,
          },
        });
        lastImportResult = res;
        confirmBtn.disabled = Number(res.valid_count || 0) === 0;
        renderImportResult(res, { phase: "preview" });
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
        if (err.details && Array.isArray(err.details.errors)) {
          lastImportResult = err.details;
          renderImportResult(err.details, { phase: "error", message: err.message });
        }
      } finally {
        isSubmittingImport = false;
        previewBtn.disabled = false;
        previewBtn.textContent = "1. Kiểm tra & Xem trước";
      }
    };

    confirmBtn.onclick = async () => {
      if (isSubmittingImport || confirmBtn.disabled) return;
      clearFormErrors(form);
      isSubmittingImport = true;
      confirmBtn.disabled = true;
      previewBtn.disabled = true;
      confirmBtn.textContent = "Đang nhập...";
      try {
        const res = await apiRequest("/api/import/confirm", {
          method: "POST",
          body: {
            data_type: form.data_type.value,
            file_name: selectedFileName,
            csv_text: selectedXlsxBase64 ? "" : form.csv_text.value,
            xlsx_base64: selectedXlsxBase64,
          },
        });
        lastImportResult = res;
        renderImportResult(res, { phase: "confirmed", message: res.message });
        showToast(
          res.message || `Đã nhập thành công ${res.valid_count} bản ghi.`,
          Number(res.error_count || 0) > 0 ? "warning" : "success"
        );
        await loadImportHistories();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
        if (err.details && Array.isArray(err.details.errors)) {
          lastImportResult = err.details;
          renderImportResult(err.details, { phase: "error", message: err.message });
          confirmBtn.disabled = true;
        } else if (lastImportResult) {
          confirmBtn.disabled = Number(lastImportResult.valid_count || 0) === 0;
        }
      } finally {
        isSubmittingImport = false;
        previewBtn.disabled = false;
        confirmBtn.textContent = "2. Xác nhận nhập dòng hợp lệ";
      }
    };

    await loadImportHistories();
  }

  await renderActiveTab();
}

async function renderResidentHouseholdView(container, user, navigate) {
  if (!user.household_id) {
    container.innerHTML = `<div class="banner banner-warning" data-empty-state="resident-household">Tài khoản của bạn chưa được gắn với hộ gia đình nào.</div>`;
    return;
  }

  async function loadResidentHousehold() {
    container.innerHTML = `<div class="card"><div class="empty-state" data-loading-state="resident-household">Đang tải thông tin hộ gia đình...</div></div>`;
    try {
      const res = await apiRequest(`/api/households/${user.household_id}`);
      const hh = res?.household;
      if (!hh) {
        container.innerHTML = `<div class="banner banner-warning" data-empty-state="resident-household">Không tìm thấy thông tin hộ gia đình.</div>`;
        return;
      }
      container.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Thông tin Hộ gia đình ${escapeHtml(hh.household_code)}</h3>
              <p class="card-subtitle">Căn hộ ${escapeHtml(hh.apartment_number)} • Tầng ${hh.floor} • Diện tích ${formatArea(hh.area)} m²</p>
            </div>
            <button type="button" class="btn btn-primary" id="res-req-change-btn">Đề xuất cập nhật / Đăng ký tạm trú</button>
          </div>
          <div class="banner banner-info" style="margin-bottom:14px;">
            Chủ hộ đại diện: <strong>${escapeHtml(hh.head_name || "—")}</strong> • Số điện thoại hộ: <strong>${escapeHtml(hh.phone || "—")}</strong> • Trạng thái: ${renderBadge(hh.status)}
            <div class="muted" style="margin-top:4px;font-size:12.5px;">Theo quy trình Maker–Checker, mọi thay đổi nhân khẩu hoặc đăng ký tạm trú sẽ được BQT kiểm tra và phê duyệt trước khi cập nhật chính thức.</div>
          </div>

          <h4 style="margin:0 0 8px;">Thành viên trong hộ (${hh.members.length})</h4>
          <div class="table-wrap" style="margin-bottom:16px;">
            <table>
              <thead><tr><th>Họ và tên</th><th>Ngày sinh</th><th>Giới tính</th><th>Số CCCD</th><th>Quan hệ</th><th>Tình trạng cư trú</th></tr></thead>
              <tbody>
                ${
                  hh.members.length
                    ? hh.members
                        .map(
                          (m) => `<tr>
                            <td class="fw-600">${escapeHtml(m.full_name)}</td>
                            <td>${formatDate(m.date_of_birth)}</td>
                            <td>${escapeHtml(m.gender || "—")}</td>
                            <td class="mono">${escapeHtml(m.id_number || "—")}</td>
                            <td>${escapeHtml(m.relationship || "—")}</td>
                            <td>${renderBadge(m.status)}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr data-empty-state="resident-members"><td colspan="6" class="empty-state">Chưa có thành viên nào trong hộ gia đình.</td></tr>`
                }
              </tbody>
            </table>
          </div>

          <h4 style="margin:0 0 8px;">Lịch sử tạm trú / tạm vắng của hộ</h4>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Nhân khẩu</th><th>Loại</th><th>Từ ngày</th><th>Đến ngày</th><th>Lý do</th></tr></thead>
              <tbody>
                ${
                  hh.residence_records.length
                    ? hh.residence_records
                        .map(
                          (r) => `<tr>
                            <td>${escapeHtml(r.resident_name)}</td>
                            <td>${renderBadge(r.type)}</td>
                            <td>${formatDate(r.from_date)}</td>
                            <td>${formatDate(r.to_date)}</td>
                            <td>${escapeHtml(r.reason || "—")}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr data-empty-state="resident-records"><td colspan="5" class="empty-state">Chưa có hồ sơ tạm trú / tạm vắng.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      `;
      document.getElementById("res-req-change-btn").onclick = () => navigate("tickets");
    } catch (err) {
      if (err && err.status === 401) return;
      container.innerHTML = `<div id="res-hh-error" class="banner banner-danger" role="alert"></div>`;
      renderInlineErrorBanner(document.getElementById("res-hh-error"), err, {
        title: "Không thể tải thông tin hộ gia đình",
        fallbackMessage: "Đã xảy ra lỗi khi tải hồ sơ hộ gia đình của bạn.",
        retryId: "res-hh-retry-btn",
        onRetry: loadResidentHousehold,
      });
    }
  }

  await loadResidentHousehold();
}
