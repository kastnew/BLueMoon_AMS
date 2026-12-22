/**
 * Màn hình Nhật ký Hoạt động, Cảnh báo Bảo mật & Sao lưu / Phục hồi Dữ liệu (UC019 - UC020)
 */

import { apiRequest, buildQuery, isNetworkError } from "../api.js";
import {
  clearFormErrors,
  closeModal,
  debounce,
  escapeHtml,
  formatDateTime,
  openConfirm,
  openModal,
  renderBadge,
  renderPagination,
  showFormError,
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

async function downloadBackupFile(url, fallbackName) {
  let res;
  try {
    res = await fetch(url, { credentials: "same-origin" });
  } catch {
    throw new Error("Không thể kết nối tới máy chủ để tải gói sao lưu. Vui lòng thử lại.");
  }

  if (!res.ok) {
    let errMsg = `Không thể tải gói sao lưu (Mã ${res.status}).`;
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

function formatSizeKb(bytes) {
  const num = Number(bytes || 0);
  if (!Number.isFinite(num) || num <= 0) return "0.0 KB";
  if (num >= 1024 * 1024) return `${(num / (1024 * 1024)).toFixed(2)} MB`;
  return `${(num / 1024).toFixed(1)} KB`;
}

function backupTypeLabel(type) {
  const key = String(type || "").toUpperCase();
  if (key === "AUTO") return "Tự động (định kỳ)";
  if (key === "MANUAL") return "Thủ công";
  return type || "—";
}

function backupFormatLabel(fileName) {
  return String(fileName || "").toLowerCase().endsWith(".mysql.zip") ? "Gói MySQL + Chứng từ (.zip)" : "SQLite + Chứng từ";
}

export async function renderSystemView(container) {
  const state = {
    tab: "audit",
    audit: { keyword: "", action: "", is_alert: "", from_date: "", to_date: "", page: 1 },
    lastBackupAction: null,
  };
  let auditRequestSeq = 0;

  container.innerHTML = `
    <div class="tabs-bar" role="tablist">
      <button type="button" class="tab-btn active" data-stab="audit">Nhật ký &amp; Cảnh báo an ninh</button>
      <button type="button" class="tab-btn" data-stab="backup">Sao lưu &amp; Phục hồi CSDL</button>
    </div>
    <div id="sys-tab-body"></div>
  `;

  const bodyEl = document.getElementById("sys-tab-body");
  const tabs = container.querySelectorAll("[data-stab]");
  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tab = btn.dataset.stab;
      tabs.forEach((b) => b.classList.toggle("active", b === btn));
      renderTab();
    });
  });

  async function renderTab() {
    if (state.tab === "audit") await renderAuditTab();
    else await renderBackupTab();
  }

  async function renderAuditTab() {
    bodyEl.innerHTML = `
      <div class="card">
        <div id="audit-alert-banner"></div>
        <div id="audit-error-banner" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:210px;">
              <label for="au-search">Tìm tài khoản / đối tượng / kết quả</label>
              <input type="text" id="au-search" value="${escapeHtml(state.audit.keyword)}" placeholder="admin_bqt, receipt:, user:..." />
            </div>
            <div class="form-group">
              <label for="au-action">Hành động</label>
              <select id="au-action"><option value="">Tất cả</option></select>
            </div>
            <div class="form-group">
              <label for="au-alert">Mức độ</label>
              <select id="au-alert">
                <option value="">Tất cả</option>
                <option value="1" ${state.audit.is_alert === "1" ? "selected" : ""}>Chỉ cảnh báo bất thường</option>
                <option value="0" ${state.audit.is_alert === "0" ? "selected" : ""}>Thao tác thông thường</option>
              </select>
            </div>
            <div class="form-group">
              <label for="au-from">Từ ngày</label>
              <input type="date" id="au-from" value="${escapeHtml(state.audit.from_date)}" />
            </div>
            <div class="form-group">
              <label for="au-to">Đến ngày</label>
              <input type="date" id="au-to" value="${escapeHtml(state.audit.to_date)}" />
            </div>
          </div>
        </div>
        <div class="banner banner-info" style="margin-bottom:12px;">
          Nguyên tắc kiểm toán (UC019): Nhật ký gốc chỉ ghi thêm mới (append-only), không thể chỉnh sửa hoặc xóa từ giao diện.
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Mã</th>
                <th>Thời gian</th>
                <th>Người thực hiện</th>
                <th>Hành động</th>
                <th>Đối tượng</th>
                <th>Kết quả</th>
                <th>Cảnh báo</th>
                <th style="text-align:right;">Xử lý</th>
              </tr>
            </thead>
            <tbody id="au-tbody"></tbody>
          </table>
        </div>
        <div class="pagination" id="au-pagination"></div>
      </div>
    `;

    const auditErrorEl = document.getElementById("audit-error-banner");
    const tbody = document.getElementById("au-tbody");
    const paginationEl = document.getElementById("au-pagination");

    async function loadLogs() {
      const reqId = ++auditRequestSeq;
      if (auditErrorEl) {
        auditErrorEl.hidden = true;
        auditErrorEl.innerHTML = "";
      }
      tbody.innerHTML = `<tr data-loading-state="audit"><td colspan="8" class="empty-state">Đang tải nhật ký hệ thống...</td></tr>`;
      try {
        const res = await apiRequest(`/api/audit-logs${buildQuery({ ...state.audit, page_size: 15 })}`);
        if (reqId !== auditRequestSeq || state.tab !== "audit") return;

        const actionSel = document.getElementById("au-action");
        const currentAct = state.audit.action;
        actionSel.innerHTML =
          `<option value="">Tất cả</option>` +
          (res.actions || [])
            .map((a) => `<option value="${escapeHtml(a)}" ${a === currentAct ? "selected" : ""}>${escapeHtml(a)}</option>`)
            .join("");

        document.getElementById("audit-alert-banner").innerHTML =
          res.alert_count > 0
            ? `<div class="banner banner-danger" style="margin-bottom:12px;">Phát hiện <strong>${res.alert_count}</strong> sự kiện cảnh báo truy cập bất thường / khóa tài khoản / lỗi sao lưu trong nhật ký.</div>`
            : "";

        tbody.innerHTML = res.items.length
          ? res.items
              .map(
                (l) => `
            <tr>
              <td class="mono">#${l.id}</td>
              <td>${formatDateTime(l.created_at)}</td>
              <td>${l.username ? `<span class="mono fw-600">${escapeHtml(l.username)}</span>` : "<span class='muted'>Khách / Hệ thống</span>"}</td>
              <td class="mono fw-600">${escapeHtml(l.action)}</td>
              <td class="mono">${escapeHtml(l.target)}</td>
              <td>${escapeHtml(l.result)}</td>
              <td>${l.is_alert ? `<span class="badge badge-danger">CẢNH BÁO</span>` : `<span class="badge badge-neutral">Bình thường</span>`}</td>
              <td style="text-align:right;">
                ${l.is_alert ? `<button type="button" class="btn btn-outline btn-sm" data-ack="${l.id}">Ghi nhận xử lý</button>` : "—"}
              </td>
            </tr>`
              )
              .join("")
          : `<tr><td colspan="8" class="empty-state">Không có bản ghi nhật ký phù hợp.</td></tr>`;

        tbody.querySelectorAll("[data-ack]").forEach((btn) => {
          btn.onclick = () => openAcknowledgeModal(Number(btn.dataset.ack), loadLogs);
        });

        renderPagination(paginationEl, {
          page: res.page,
          pageSize: res.page_size,
          total: res.total,
          onPageChange: (p) => {
            state.audit.page = p;
            loadLogs();
          },
        });
      } catch (err) {
        if (reqId !== auditRequestSeq || state.tab !== "audit") return;
        if (err && err.status === 401) return;
        const network = isNetworkError(err);
        tbody.innerHTML = `<tr data-error-state="audit"><td colspan="8" class="empty-state">Không thể tải nhật ký hoạt động.</td></tr>`;
        paginationEl.innerHTML = "";
        if (auditErrorEl) {
          auditErrorEl.hidden = false;
          auditErrorEl.dataset.errorType = network ? "network" : "request";
          auditErrorEl.innerHTML = `
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
              <div>
                <strong>${network ? "Mất kết nối tới máy chủ" : "Không thể tải nhật ký hệ thống"}</strong>
                <div>${escapeHtml(err?.message || "Đã xảy ra lỗi khi tải nhật ký.")}</div>
              </div>
              <button type="button" class="btn btn-outline btn-sm" id="au-retry-btn">Thử lại</button>
            </div>
          `;
          const retryBtn = document.getElementById("au-retry-btn");
          if (retryBtn) retryBtn.onclick = loadLogs;
        }
      }
    }

    document.getElementById("au-search").addEventListener(
      "input",
      debounce((e) => {
        state.audit.keyword = e.target.value;
        state.audit.page = 1;
        loadLogs();
      })
    );
    document.getElementById("au-action").addEventListener("change", (e) => {
      state.audit.action = e.target.value;
      state.audit.page = 1;
      loadLogs();
    });
    document.getElementById("au-alert").addEventListener("change", (e) => {
      state.audit.is_alert = e.target.value;
      state.audit.page = 1;
      loadLogs();
    });
    document.getElementById("au-from").addEventListener("change", (e) => {
      state.audit.from_date = e.target.value;
      state.audit.page = 1;
      loadLogs();
    });
    document.getElementById("au-to").addEventListener("change", (e) => {
      state.audit.to_date = e.target.value;
      state.audit.page = 1;
      loadLogs();
    });

    await loadLogs();
  }

  function openAcknowledgeModal(logId, onDone) {
    openModal({
      title: `Ghi nhận xử lý cảnh báo #${logId}`,
      bodyHtml: `
        <form id="ack-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Kết quả xác minh &amp; hướng xử lý <span class="req">*</span></label>
            <textarea name="note" rows="3" placeholder="Ví dụ: Đã liên hệ chủ hộ xác minh và mở khóa tài khoản..." required></textarea>
            <span class="field-error" data-error-for="note"></span>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="ack-cancel">Hủy</button>
        <button type="submit" form="ack-form" class="btn btn-primary" id="ack-submit">Lưu ghi nhận</button>
      `,
    });
    document.getElementById("ack-cancel").onclick = closeModal;
    const form = document.getElementById("ack-form");
    const submitBtn = document.getElementById("ack-submit");
    let isSubmitting = false;
    form.onsubmit = async (e) => {
      e.preventDefault();
      if (isSubmitting || submitBtn.disabled) return;
      clearFormErrors(form);
      isSubmitting = true;
      submitBtn.disabled = true;
      submitBtn.textContent = "Đang lưu...";
      try {
        const res = await apiRequest(`/api/audit-logs/${logId}/acknowledge`, {
          method: "POST",
          body: { note: form.note.value },
        });
        closeModal();
        showToast(res.message, "success");
        onDone();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      } finally {
        isSubmitting = false;
        if (submitBtn && submitBtn.isConnected) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Lưu ghi nhận";
        }
      }
    };
  }

  function renderBackupActionBannerHtml(actionState) {
    if (!actionState) return "";
    const cls = actionState.ok ? "banner-success" : "banner-danger";
    const stateTag = actionState.ok ? "success" : "error";
    return `
      <div class="banner ${cls}" id="bk-action-result" role="${actionState.ok ? "status" : "alert"}" data-backup-action-state="${stateTag}" style="margin-bottom:12px;">
        <strong>${escapeHtml(actionState.title)}:</strong> ${escapeHtml(actionState.message)}
        ${actionState.detail ? `<div style="margin-top:4px;font-size:12.5px;">${escapeHtml(actionState.detail)}</div>` : ""}
      </div>
    `;
  }

  async function renderBackupTab() {
    bodyEl.innerHTML = `<div class="card"><div class="empty-state" data-loading-state="backups">Đang tải danh sách gói sao lưu...</div></div>`;
    let res;
    try {
      res = await apiRequest("/api/backups");
    } catch (err) {
      if (err && err.status === 401) return;
      const network = isNetworkError(err);
      bodyEl.innerHTML = `
        <div class="banner banner-danger" id="bk-load-error" role="alert" data-error-type="${network ? "network" : "request"}">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
            <div>
              <strong>${network ? "Mất kết nối tới máy chủ" : "Không thể tải danh sách sao lưu"}</strong>
              <div>${escapeHtml(err?.message || "Đã xảy ra lỗi khi tải trạng thái sao lưu.")}</div>
            </div>
            <button type="button" class="btn btn-outline btn-sm" id="bk-retry-btn">Thử lại</button>
          </div>
        </div>
      `;
      const retryBtn = document.getElementById("bk-retry-btn");
      if (retryBtn) retryBtn.onclick = renderBackupTab;
      return;
    }

    const items = Array.isArray(res.items) ? res.items : [];
    const verifiedItems = items.filter((b) => b.status === "VERIFIED" && b.exists_on_disk);
    const failedItems = items.filter((b) => b.status === "FAILED");
    const corruptedItems = items.filter((b) => b.status === "CORRUPTED" || (b.status === "VERIFIED" && !b.exists_on_disk));
    const latestVerified = verifiedItems[0] || null;
    const latestAny = items[0] || null;

    const warningHtml = !latestVerified
      ? `<div class="banner banner-warning" data-backup-warning="true" style="margin-bottom:12px;">
           <strong>Cảnh báo mốc sao lưu:</strong> Chưa có gói sao lưu nào đạt trạng thái <strong>Toàn vẹn (VERIFIED)</strong> và còn tồn tại trên đĩa. Hãy tạo bản sao lưu mới và kiểm tra lại.
         </div>`
      : failedItems.length > 0 || corruptedItems.length > 0
        ? `<div class="banner banner-warning" data-backup-warning="true" style="margin-bottom:12px;">
             <strong>Cảnh báo trạng thái gói:</strong> Có <strong>${failedItems.length}</strong> gói thất bại và <strong>${corruptedItems.length}</strong> gói hỏng / thiếu tệp trên đĩa. Hệ thống chặn phục hồi từ các gói không đạt toàn vẹn.
           </div>`
        : "";

    bodyEl.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Quản lý Sao lưu &amp; Phục hồi Cơ sở dữ liệu (UC020)</h3>
            <p class="card-subtitle">Theo dõi mốc sao lưu, kiểm tra toàn vẹn (SHA-256 + chứng từ đính kèm) và xác nhận phục hồi an toàn</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn btn-outline" id="bk-refresh-btn">Làm mới</button>
            <button type="button" class="btn btn-primary" id="bk-create-btn">+ Tạo bản sao lưu thủ công</button>
          </div>
        </div>

        <div id="bk-action-slot">${renderBackupActionBannerHtml(state.lastBackupAction)}</div>
        ${warningHtml}

        <div class="kpi-grid" style="margin-bottom:14px;" data-backup-summary>
          <div class="kpi-card">
            <div class="kpi-label">Mốc toàn vẹn gần nhất</div>
            <div class="kpi-value" style="font-size:16px;" id="bk-latest-verified">${latestVerified ? formatDateTime(latestVerified.created_at) : "Chưa có"}</div>
            <div class="kpi-meta">${latestVerified ? `${escapeHtml(latestVerified.file_name)} (${formatSizeKb(latestVerified.size_bytes)})` : "Cần tạo bản sao lưu đạt VERIFIED"}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Gói toàn vẹn (sẵn sàng phục hồi)</div>
            <div class="kpi-value text-success">${verifiedItems.length}</div>
            <div class="kpi-meta">Tổng số bản ghi sao lưu: ${items.length}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Gói thất bại / Hỏng / Thiếu tệp</div>
            <div class="kpi-value ${failedItems.length + corruptedItems.length > 0 ? "text-danger" : ""}">${failedItems.length + corruptedItems.length}</div>
            <div class="kpi-meta">Thất bại: ${failedItems.length} • Hỏng/Thiếu: ${corruptedItems.length}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Lần chạy gần nhất</div>
            <div class="kpi-value" style="font-size:16px;">${latestAny ? renderBadge(latestAny.status) : "—"}</div>
            <div class="kpi-meta">${latestAny ? `${escapeHtml(backupTypeLabel(latestAny.type))} • ${formatDateTime(latestAny.created_at)}` : "Chưa có lịch sử sao lưu"}</div>
          </div>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Mã</th>
                <th>Tên gói sao lưu &amp; Định dạng</th>
                <th>Loại</th>
                <th class="num">Dung lượng</th>
                <th>Người tạo</th>
                <th>Mốc thời gian</th>
                <th>Trạng thái gói</th>
                <th style="text-align:right;">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              ${
                items.length
                  ? items
                      .map((b) => {
                        const onDisk = Boolean(b.exists_on_disk);
                        const canRestore = b.status === "VERIFIED" && onDisk;
                        const canDownload = b.status !== "FAILED" && onDisk;
                        return `
                  <tr data-backup-id="${b.id}" data-backup-status="${escapeHtml(b.status)}" data-backup-exists="${onDisk ? "true" : "false"}">
                    <td class="mono">#${b.id}</td>
                    <td>
                      <div class="mono fw-600">${escapeHtml(b.file_name)}</div>
                      <div class="muted" style="font-size:12px;">${escapeHtml(backupFormatLabel(b.file_name))} • ${onDisk ? "Có tệp trên đĩa" : `<span class="text-danger fw-600">Thiếu tệp trên đĩa</span>`}</div>
                    </td>
                    <td><span class="badge badge-info">${escapeHtml(backupTypeLabel(b.type))}</span></td>
                    <td class="num">${formatSizeKb(b.size_bytes)}</td>
                    <td>${escapeHtml(b.created_by_name || "Hệ thống")}</td>
                    <td>${formatDateTime(b.created_at)}</td>
                    <td>
                      ${renderBadge(b.status)}
                      ${!onDisk && b.status !== "FAILED" ? `<div class="text-danger" style="font-size:11.5px;margin-top:2px;">Không tìm thấy tệp</div>` : ""}
                    </td>
                    <td>
                      <div class="row-actions" data-bk-actions="${b.id}">
                        <button type="button" class="btn btn-outline btn-sm" data-bk-verify="${b.id}" data-bk-name="${escapeHtml(b.file_name)}">Kiểm tra</button>
                        <button type="button" class="btn btn-outline btn-sm" data-bk-dl="${b.id}" data-bk-name="${escapeHtml(b.file_name)}" ${canDownload ? "" : "disabled"}>Tải về</button>
                        <button type="button" class="btn btn-warning btn-sm" data-bk-restore="${b.id}" data-bk-name="${escapeHtml(b.file_name)}" data-bk-time="${escapeHtml(formatDateTime(b.created_at))}" ${canRestore ? "" : "disabled"}>Phục hồi</button>
                      </div>
                    </td>
                  </tr>`;
                      })
                      .join("")
                  : `<tr><td colspan="8" class="empty-state">Chưa có bản sao lưu nào.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    const actionSlot = document.getElementById("bk-action-slot");
    const createBtn = document.getElementById("bk-create-btn");
    const refreshBtn = document.getElementById("bk-refresh-btn");
    let backupBusy = false;

    function setBackupActionResult(actionState) {
      state.lastBackupAction = actionState;
      if (actionSlot) actionSlot.innerHTML = renderBackupActionBannerHtml(actionState);
    }

    function setBackupBusy(busy, activeBtn = null, activeText = "") {
      backupBusy = busy;
      if (createBtn) createBtn.disabled = busy;
      if (refreshBtn) refreshBtn.disabled = busy;
      bodyEl.querySelectorAll("[data-bk-verify], [data-bk-dl], [data-bk-restore]").forEach((btn) => {
        if (busy) {
          btn.dataset.prevDisabled = btn.disabled ? "1" : "0";
          btn.disabled = true;
        } else {
          btn.disabled = btn.dataset.prevDisabled === "1";
        }
      });
      if (activeBtn && activeText) {
        activeBtn.textContent = activeText;
      }
    }

    if (refreshBtn) {
      refreshBtn.onclick = () => {
        if (backupBusy) return;
        renderBackupTab();
      };
    }

    if (createBtn) {
      createBtn.onclick = async () => {
        if (backupBusy) return;
        const origText = createBtn.textContent;
        setBackupBusy(true, createBtn, "Đang tạo bản sao...");
        try {
          const out = await apiRequest("/api/backups", { method: "POST", body: { type: "MANUAL" } });
          const status = String(out?.backup?.status || "").toUpperCase();
          if (status === "VERIFIED") {
            const msg = out.message || `Đã tạo bản sao lưu ${out.backup.file_name} (VERIFIED).`;
            setBackupActionResult({
              ok: true,
              title: "Tạo bản sao lưu thành công",
              message: msg,
              detail: `Mốc: ${formatDateTime(out.backup.created_at)} • Dung lượng: ${formatSizeKb(out.backup.size_bytes)}`,
            });
            showToast(msg, "success");
          } else {
            const errMsg = out?.message || `Bản sao lưu không đạt trạng thái VERIFIED (${status || "UNKNOWN"}).`;
            setBackupActionResult({
              ok: false,
              title: "Tạo bản sao lưu thất bại",
              message: errMsg,
              detail: "Vui lòng kiểm tra Nhật ký & Cảnh báo an ninh để xem nguyên nhân.",
            });
            showToast(errMsg, "error");
          }
          await renderBackupTab();
        } catch (err) {
          if (err && err.status === 401) return;
          const errMsg = err?.message || "Không tạo được gói sao lưu.";
          setBackupActionResult({
            ok: false,
            title: "Tạo bản sao lưu thất bại",
            message: errMsg,
            detail: "API trả lỗi nên không ghi nhận thành công. Kiểm tra nhật ký và cấu hình sao lưu.",
          });
          showToast(errMsg, "error");
          setBackupBusy(false);
          createBtn.textContent = origText;
          await renderBackupTab();
        }
      };
    }

    bodyEl.querySelectorAll("[data-bk-verify]").forEach((btn) => {
      btn.onclick = async () => {
        if (backupBusy) return;
        const origText = btn.textContent;
        const bkName = btn.dataset.bkName || `#${btn.dataset.bkVerify}`;
        setBackupBusy(true, btn, "Đang kiểm tra...");
        try {
          const out = await apiRequest(`/api/backups/${btn.dataset.bkVerify}/verify`, { method: "POST" });
          const status = String(out?.backup?.status || "").toUpperCase();
          const ok = status === "VERIFIED";
          const msg = out?.message || `Kết quả kiểm tra toàn vẹn: ${status}.`;
          setBackupActionResult({
            ok,
            title: ok ? `Kiểm tra toàn vẹn đạt (${bkName})` : `Kiểm tra toàn vẹn thất bại (${bkName})`,
            message: msg,
            detail: ok
              ? "Checksum CSDL và gói chứng từ khớp mốc sao lưu, sẵn sàng phục hồi."
              : "Gói sao lưu bị hỏng, thiếu tệp hoặc sai checksum — đã chặn phục hồi từ gói này.",
          });
          showToast(msg, ok ? "success" : "error");
          await renderBackupTab();
        } catch (err) {
          if (err && err.status === 401) return;
          const errMsg = err?.message || "Không thể kiểm tra toàn vẹn gói sao lưu.";
          setBackupActionResult({
            ok: false,
            title: `Lỗi kiểm tra gói (${bkName})`,
            message: errMsg,
          });
          showToast(errMsg, "error");
          setBackupBusy(false);
          btn.textContent = origText;
        }
      };
    });

    bodyEl.querySelectorAll("[data-bk-dl]").forEach((btn) => {
      btn.onclick = async () => {
        if (backupBusy || btn.disabled) return;
        const origText = btn.textContent;
        const bkName = btn.dataset.bkName || `backup_${btn.dataset.bkDl}`;
        setBackupBusy(true, btn, "Đang tải...");
        try {
          await downloadBackupFile(`/api/backups/${btn.dataset.bkDl}/download`, bkName);
          showToast(`Đã tải xuống gói sao lưu ${bkName}.`, "success");
        } catch (err) {
          if (err && err.status === 401) return;
          const errMsg = err?.message || "Không thể tải gói sao lưu.";
          setBackupActionResult({
            ok: false,
            title: `Tải gói sao lưu thất bại (${bkName})`,
            message: errMsg,
          });
          showToast(errMsg, "error");
        } finally {
          setBackupBusy(false);
          btn.textContent = origText;
        }
      };
    });

    bodyEl.querySelectorAll("[data-bk-restore]").forEach((btn) => {
      btn.onclick = async () => {
        if (backupBusy || btn.disabled) return;
        const bkName = btn.dataset.bkName || `#${btn.dataset.bkRestore}`;
        const bkTime = btn.dataset.bkTime || "—";
        const ok = await openConfirm({
          title: "Xác nhận Phục hồi Cơ sở dữ liệu & Chứng từ",
          message: `Hệ thống sẽ kiểm tra lại toàn vẹn gói <strong>${escapeHtml(bkName)}</strong> (mốc <strong>${escapeHtml(bkTime)}</strong>), tạo điểm bảo vệ an toàn rồi khôi phục đồng bộ CSDL và kho chứng từ. Thao tác này sẽ ghi đè dữ liệu hiện tại. Bạn chắc chắn muốn tiếp tục?`,
          confirmText: "Xác nhận phục hồi",
          danger: true,
        });
        if (!ok) return;
        const origText = btn.textContent;
        setBackupBusy(true, btn, "Đang phục hồi...");
        try {
          const out = await apiRequest(`/api/backups/${btn.dataset.bkRestore}/restore`, { method: "POST" });
          const verifiedOk = String(out?.status || "").toUpperCase() === "RESTORED_AND_VERIFIED";
          if (!verifiedOk) {
            const errMsg = out?.message || "Phục hồi không trả về trạng thái xác minh thành công.";
            setBackupActionResult({
              ok: false,
              title: `Phục hồi thất bại (${bkName})`,
              message: errMsg,
            });
            showToast(errMsg, "error");
            setBackupBusy(false);
            btn.textContent = origText;
            return;
          }
          const msg = out.message || "Đã phục hồi và xác minh CSDL cùng chứng từ.";
          setBackupActionResult({
            ok: true,
            title: `Phục hồi thành công từ ${bkName}`,
            message: msg,
            detail: `Trạng thái API: ${out.status} • Mốc gốc: ${bkTime}`,
          });
          showToast(msg, "success");
          await renderBackupTab();
        } catch (err) {
          if (err && err.status === 401) return;
          const errMsg = err?.message || "Không thể phục hồi CSDL và chứng từ.";
          setBackupActionResult({
            ok: false,
            title: `Phục hồi thất bại (${bkName})`,
            message: errMsg,
            detail: "Dữ liệu hiện tại được giữ nguyên hoặc đã được bảo vệ. Kiểm tra Nhật ký & Cảnh báo an ninh để xem chi tiết.",
          });
          showToast(errMsg, "error");
          setBackupBusy(false);
          btn.textContent = origText;
        }
      };
    });
  }

  await renderTab();
}
