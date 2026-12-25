/**
 * Màn hình Quản lý Yêu cầu / Phản ánh Ticket theo cơ chế Maker-Checker, đối chiếu cũ/mới & Chứng từ (UC008 - UC009)
 */

import { apiRequest, buildQuery, isNetworkError } from "../api.js";
import {
  clearFormErrors,
  closeModal,
  debounce,
  escapeHtml,
  formatBillingMonth,
  formatDate,
  formatDateTime,
  formatVnd,
  openModal,
  renderBadge,
  renderPagination,
  showFormError,
  showToast,
  ticketTypeLabel,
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

async function readFileAsBase64(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}

async function downloadTicketAttachment(url, fallbackName) {
  let res;
  try {
    res = await fetch(url, { credentials: "same-origin" });
  } catch {
    throw new Error("Không thể kết nối tới máy chủ để tải chứng từ đính kèm. Vui lòng thử lại.");
  }

  if (!res.ok) {
    let errMsg = `Không thể tải chứng từ (Mã ${res.status}).`;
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

function renderTicketProposedHtml(t) {
  const p = t.proposed_json;
  const diffs = Array.isArray(t.diff_fields) ? t.diff_fields : [];
  if (p && p.action === "ADD_RESIDENT") {
    return `
      <div class="banner banner-info" style="margin:12px 0;">
        <strong>Dữ liệu nhân khẩu đề xuất bổ sung (chưa ghi vào CSDL chính thức):</strong>
        <div style="margin-top:6px;">
          Họ tên: <strong>${escapeHtml(p.full_name)}</strong> • Ngày sinh: <strong>${formatDate(p.date_of_birth)}</strong> •
          Giới tính: ${escapeHtml(p.gender)} • CCCD: <span class="mono">${escapeHtml(p.id_number || "—")}</span> •
          Quan hệ: <strong>${escapeHtml(p.relationship)}</strong>
        </div>
      </div>
    `;
  }
  if (p && (p.action === "UPDATE_RESIDENT" || p.action === "UPDATE_HOUSEHOLD") && diffs.length) {
    return `
      <div class="banner ${t.has_conflict ? "banner-warning" : "banner-info"}" style="margin:12px 0;" data-ticket-diff data-has-conflict="${t.has_conflict ? "true" : "false"}">
        <strong>Đối chiếu dữ liệu Cũ → Mới (${p.action === "UPDATE_RESIDENT" ? "Sửa nhân khẩu" : "Cập nhật hộ"}):</strong>
        ${
          t.has_conflict
            ? `<div class="text-danger fw-600" style="margin-top:4px;">CẢNH BÁO (UC009 luồng 2b): Hồ sơ gốc đã bị thay đổi kể từ lúc cư dân gửi yêu cầu! Hãy đối chiếu cột "Hiện tại trong CSDL" trước khi phê duyệt hoặc tải lại dữ liệu mới nhất.</div>`
            : ""
        }
        <div class="table-wrap" style="margin-top:8px;">
          <table>
            <thead><tr><th>Trường</th><th>Giá trị cũ (lúc gửi)</th><th>Đề xuất mới</th><th>Hiện tại trong CSDL</th></tr></thead>
            <tbody>
              ${diffs
                .map(
                  (d) => `<tr data-diff-field="${escapeHtml(d.field)}" data-changed="${d.changed_since_submit ? "true" : "false"}">
                    <td class="fw-600">${escapeHtml(d.label)}</td>
                    <td>${escapeHtml(d.old_value || "—")}</td>
                    <td class="fw-700 text-success">${escapeHtml(d.new_value || "—")}</td>
                    <td class="${d.changed_since_submit ? "text-danger fw-700" : ""}">${escapeHtml(d.current_value || "—")}${d.changed_since_submit ? " (đã đổi)" : ""}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }
  if (p && p.action === "REGISTER_RESIDENCE") {
    return `
      <div class="banner banner-info" style="margin:12px 0;">
        <strong>Đề xuất đăng ký Tạm trú / Tạm vắng:</strong>
        <div style="margin-top:6px;">
          Nhân khẩu: <strong>${escapeHtml(p.resident_name || "#" + p.resident_id)}</strong> •
          Loại: ${renderBadge(p.type)} • Từ <strong>${formatDate(p.from_date)}</strong> đến <strong>${formatDate(p.to_date)}</strong>
          ${p.address ? ` • Địa chỉ: <strong>${escapeHtml(p.address)}</strong>` : ""}
          • Lý do: ${escapeHtml(p.reason || "—")}
        </div>
      </div>
    `;
  }
  if (p && p.action === "DISPUTE_FEE") {
    return `
      <div class="banner banner-warning" style="margin:12px 0;">
        <strong>Khoản thu bị phản ánh sai sót:</strong>
        <div style="margin-top:6px;">
          Hóa đơn #${p.invoice_id} — <strong>${escapeHtml(p.fee_name)}</strong> (Kỳ ${formatBillingMonth(p.billing_month)}) •
          Phải thu: <strong>${formatVnd(p.amount)} đ</strong> • Đã nộp: <strong>${formatVnd(p.paid_amount)} đ</strong>
        </div>
      </div>
    `;
  }
  return "";
}

function renderTicketResponseHtml(t) {
  if (!t.response) return "";
  return `
    <div class="banner ${t.status === "REJECTED" ? "banner-danger" : "banner-success"}" style="margin-top:12px;" data-ticket-response>
      <strong>Phản hồi của BQT (${escapeHtml(t.handler_name || "BQT")} • ${formatDateTime(t.responded_at)}):</strong>
      <div style="margin-top:4px;">${escapeHtml(t.response)}</div>
    </div>
  `;
}

export async function renderTicketsView(container, { user }) {
  const isAdmin = user.role === "ADMIN_BQT";
  const isResident = user.role === "CU_DAN";
  const state = { keyword: "", status: "", type: "", page: 1 };
  let ticketsRequestSeq = 0;

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-filters">
          <div class="form-group" style="min-width:220px;">
            <label for="tk-search">Tìm kiếm tiêu đề / nội dung / hộ</label>
            <input type="text" id="tk-search" placeholder="Nhập từ khóa..." />
          </div>
          <div class="form-group">
            <label for="tk-type">Loại yêu cầu</label>
            <select id="tk-type">
              <option value="">Tất cả</option>
              <option value="NHAN_KHAU">Thêm/sửa nhân khẩu</option>
              <option value="TAM_TRU_TAM_VANG">Đăng ký tạm trú/tạm vắng</option>
              <option value="SAI_PHI">Phản ánh sai phí</option>
              <option value="HO_CAN_HO">Cập nhật hộ / căn hộ</option>
              <option value="KHAC">Yêu cầu khác</option>
            </select>
          </div>
          <div class="form-group">
            <label for="tk-status">Trạng thái</label>
            <select id="tk-status">
              <option value="">Tất cả</option>
              <option value="PENDING">Chờ duyệt</option>
              <option value="NEED_INFO">Cần bổ sung</option>
              <option value="APPROVED">Đã duyệt</option>
              <option value="REJECTED">Từ chối</option>
            </select>
          </div>
        </div>
        <div class="toolbar-actions">
          ${isResident ? `<button type="button" class="btn btn-primary" id="tk-create-btn">+ Gửi yêu cầu / Phản ánh</button>` : ""}
        </div>
      </div>

      <div id="tk-error" class="banner banner-danger" role="alert" style="margin-bottom:12px;" hidden></div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Mã</th>
              <th>Loại</th>
              <th>Tiêu đề &amp; Hộ gửi</th>
              <th>Ngày gửi</th>
              <th>Trạng thái</th>
              <th>Người xử lý</th>
              <th style="text-align:right;">Thao tác</th>
            </tr>
          </thead>
          <tbody id="tk-tbody"></tbody>
        </table>
      </div>
      <div class="pagination" id="tk-pagination"></div>
    </div>
  `;

  const errorEl = document.getElementById("tk-error");
  const tbody = document.getElementById("tk-tbody");
  const paginationEl = document.getElementById("tk-pagination");

  function clearListError() {
    if (!errorEl) return;
    errorEl.hidden = true;
    errorEl.innerHTML = "";
    errorEl.removeAttribute("data-error-type");
  }

  function showListError(err, onRetry) {
    if (!errorEl) return;
    const network = isNetworkError(err);
    errorEl.hidden = false;
    errorEl.dataset.errorType = network ? "network" : "request";
    errorEl.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
        <div>
          <strong>${escapeHtml(network ? "Mất kết nối tới máy chủ" : "Không thể tải danh sách yêu cầu")}</strong>
          <div>${escapeHtml(err?.message || "Đã xảy ra lỗi khi tải danh sách yêu cầu / phản ánh.")}</div>
        </div>
        <button type="button" class="btn btn-outline btn-sm" id="tk-retry-btn">Thử lại</button>
      </div>
    `;
    const retryBtn = document.getElementById("tk-retry-btn");
    if (retryBtn) {
      retryBtn.onclick = () => {
        retryBtn.disabled = true;
        retryBtn.textContent = "Đang thử lại...";
        onRetry();
      };
    }
  }

  async function loadTickets() {
    const reqId = ++ticketsRequestSeq;
    clearListError();
    tbody.innerHTML = `<tr data-loading-state="tickets"><td colspan="7" class="empty-state">Đang tải danh sách yêu cầu / phản ánh...</td></tr>`;
    try {
      const res = await apiRequest(`/api/tickets${buildQuery({ ...state, page_size: 12 })}`);
      if (reqId !== ticketsRequestSeq) return;
      const hasFilters = Boolean(state.keyword.trim() || state.status || state.type);
      tbody.innerHTML = res.items.length
        ? res.items
            .map(
              (t) => `
          <tr>
            <td class="mono fw-700">#${t.id}</td>
            <td><span class="badge badge-info">${escapeHtml(ticketTypeLabel(t.type))}</span></td>
            <td>
              <div class="fw-600">${escapeHtml(t.title)} ${t.has_attachment ? `<span class="badge badge-neutral">📎 Chứng từ</span>` : ""}</div>
              <div class="muted" style="font-size:14px;">Hộ ${escapeHtml(t.household_code)} (Căn ${escapeHtml(t.apartment_number)}) • ${escapeHtml(t.author_name || "")}</div>
            </td>
            <td>${formatDateTime(t.created_at)}</td>
            <td>${renderBadge(t.status)}</td>
            <td>${escapeHtml(t.handler_name || "Chưa phân công")}</td>
            <td style="text-align:right;">
              <button type="button" class="btn btn-outline btn-sm" data-tk-view="${t.id}">
                ${isAdmin && (t.status === "PENDING" || t.status === "NEED_INFO") ? "Xem &amp; Duyệt" : isResident && t.status === "NEED_INFO" ? "Xem &amp; Bổ sung" : "Chi tiết"}
              </button>
            </td>
          </tr>`
            )
            .join("")
        : `<tr data-empty-state="tickets" data-filtered="${hasFilters ? "true" : "false"}">
            <td colspan="7" class="empty-state">
              <div>${hasFilters ? "Không có yêu cầu / phản ánh nào khớp bộ lọc hiện tại." : "Chưa có yêu cầu / phản ánh nào."}</div>
              ${hasFilters ? `<button type="button" class="btn btn-outline btn-sm" style="margin-top:8px;" id="tk-clear-filters-btn">Xóa bộ lọc</button>` : ""}
            </td>
          </tr>`;

      const clearBtn = document.getElementById("tk-clear-filters-btn");
      if (clearBtn) {
        clearBtn.onclick = () => {
          state.keyword = "";
          state.status = "";
          state.type = "";
          state.page = 1;
          document.getElementById("tk-search").value = "";
          document.getElementById("tk-type").value = "";
          document.getElementById("tk-status").value = "";
          loadTickets();
        };
      }

      tbody.querySelectorAll("[data-tk-view]").forEach((btn) => {
        btn.onclick = () => openTicketDetailModal(Number(btn.dataset.tkView));
      });

      renderPagination(paginationEl, {
        page: res.page,
        pageSize: res.page_size,
        total: res.total,
        onPageChange: (p) => {
          state.page = p;
          loadTickets();
        },
      });
    } catch (err) {
      if (reqId !== ticketsRequestSeq) return;
      if (err && err.status === 401) return;
      tbody.innerHTML = `<tr data-error-state="tickets"><td colspan="7" class="empty-state">Không thể tải danh sách yêu cầu.</td></tr>`;
      paginationEl.innerHTML = "";
      showListError(err, loadTickets);
    }
  }

  async function openTicketDetailModal(ticketId) {
    let res;
    try {
      res = await apiRequest(`/api/tickets/${ticketId}`);
    } catch (err) {
      if (err && err.status === 401) return;
      showToast(err?.message || "Không thể tải chi tiết yêu cầu.", "error");
      return;
    }

    let currentTicket = res.ticket;
    const isProcessable = (t) => isAdmin && (t.status === "PENDING" || t.status === "NEED_INFO");
    const canProcessInitial = isProcessable(currentTicket);
    const canSupplement = isResident && currentTicket.status === "NEED_INFO";
    const pInitial = currentTicket.proposed_json;
    const showApplyOptions = Boolean(pInitial && pInitial.action !== "DISPUTE_FEE");

    function renderForceOverwriteControl(t) {
      if (!isProcessable(t) || !t.has_conflict) return "";
      return `
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:6px;color:var(--danger);" data-force-overwrite-label>
          <input type="checkbox" name="force_overwrite" style="width:auto;" />
          <span>Tôi đã đối chiếu lại và xác nhận ghi đè hồ sơ đã đổi</span>
        </label>
      `;
    }

    const attachmentHtml = currentTicket.has_attachment
      ? `<div style="margin-top:10px;">
           <button type="button" class="btn btn-outline btn-sm" id="tk-dl-att">📎 Tải chứng từ đính kèm (${escapeHtml(currentTicket.attachment_name || "file")})</button>
           <div id="tk-att-error" class="field-error" style="margin-top:4px;"></div>
         </div>`
      : "";

    openModal({
      title: `Yêu cầu #${currentTicket.id} — ${ticketTypeLabel(currentTicket.type)}`,
      bodyHtml: `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
          <div><strong>${escapeHtml(currentTicket.title)}</strong></div>
          <div id="tk-status-badge-wrap">${renderBadge(currentTicket.status)}</div>
        </div>
        <div class="muted" style="font-size:14px;margin-bottom:10px;">
          Hộ <strong>${escapeHtml(currentTicket.household_code)}</strong> (Căn ${escapeHtml(currentTicket.apartment_number)}) • Người gửi: ${escapeHtml(currentTicket.author_name)} • Lúc: ${formatDateTime(currentTicket.created_at)}
        </div>
        <div style="padding:12px;background:var(--surface-alt);border:1px solid var(--border);border-radius:8px;white-space:pre-wrap;">${escapeHtml(currentTicket.content)}</div>
        ${attachmentHtml}
        <div id="tk-proposed-wrap">${renderTicketProposedHtml(currentTicket)}</div>
        <div id="tk-response-wrap">${renderTicketResponseHtml(currentTicket)}</div>
        <div id="tk-conflict-alert" class="banner banner-warning" style="margin-top:12px;" hidden></div>
        ${
          canProcessInitial
            ? `<form id="tk-process-form" class="form-stack" style="margin-top:16px;border-top:1px solid var(--border);padding-top:14px;" novalidate>
                <div class="form-alert" hidden></div>
                <div class="form-grid-2">
                  <div class="form-group">
                    <label for="tk-decision">Quyết định xử lý <span class="req">*</span></label>
                    <select name="decision" id="tk-decision">
                      <option value="APPROVED">Phê duyệt (APPROVED)</option>
                      <option value="NEED_INFO">Yêu cầu bổ sung (NEED_INFO)</option>
                      <option value="REJECTED">Từ chối (REJECTED)</option>
                    </select>
                  </div>
                  ${
                    showApplyOptions
                      ? `<div class="form-group" style="justify-content:flex-end;">
                          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
                            <input type="checkbox" name="apply_changes" id="tk-apply-changes" checked style="width:auto;" />
                            <span>Tự động áp dụng thay đổi vào CSDL khi duyệt</span>
                          </label>
                          <div id="tk-force-wrap">${renderForceOverwriteControl(currentTicket)}</div>
                        </div>`
                      : ""
                  }
                </div>
                <div class="form-group">
                  <label for="tk-process-response">Nội dung phản hồi / Lý do (bắt buộc khi Từ chối hoặc Cần bổ sung)</label>
                  <textarea id="tk-process-response" name="response" rows="3" placeholder="Nhập phản hồi gửi tới cư dân..."></textarea>
                  <span class="field-error" data-error-for="response"></span>
                </div>
              </form>`
            : ""
        }
        ${
          canSupplement
            ? `<form id="tk-supplement-form" class="form-stack" style="margin-top:16px;border-top:1px solid var(--border);padding-top:14px;" novalidate>
                <div class="form-alert" hidden></div>
                <div class="form-group">
                  <label for="tk-supplement-content">Nội dung bổ sung <span class="req">*</span></label>
                  <textarea id="tk-supplement-content" name="content" rows="3" placeholder="Nhập thông tin Ban Quản trị yêu cầu..."></textarea>
                  <span class="field-error" data-error-for="content"></span>
                </div>
                <div class="form-group">
                  <label for="tk-supplement-file">Chứng từ mới (JPG, PNG, PDF — tối đa 5 MB, tùy chọn)</label>
                  <input type="file" id="tk-supplement-file" accept=".jpg,.jpeg,.png,.pdf" />
                  ${currentTicket.has_attachment ? `<span class="muted" style="font-size:13px;">Tệp mới sẽ thay chứng từ đang đính kèm.</span>` : ""}
                  <span class="field-error" data-error-for="attachment"></span>
                </div>
              </form>`
            : ""
        }
      `,
      footerHtml: canProcessInitial
        ? `<button type="button" class="btn btn-outline" id="tk-det-close">Đóng</button>
           <button type="submit" form="tk-process-form" class="btn btn-primary" id="tk-process-submit">Xác nhận xử lý</button>`
        : canSupplement
          ? `<button type="button" class="btn btn-outline" id="tk-det-close">Đóng</button>
             <button type="submit" form="tk-supplement-form" class="btn btn-primary" id="tk-supplement-submit">Gửi bổ sung</button>`
          : `<button type="button" class="btn btn-primary" id="tk-det-close">Đóng</button>`,
    });

    document.getElementById("tk-det-close").onclick = closeModal;
    const dlAttBtn = document.getElementById("tk-dl-att");
    const attErrEl = document.getElementById("tk-att-error");
    if (dlAttBtn) {
      dlAttBtn.onclick = async () => {
        if (attErrEl) attErrEl.textContent = "";
        dlAttBtn.disabled = true;
        const originalText = dlAttBtn.textContent;
        dlAttBtn.textContent = "Đang tải chứng từ...";
        try {
          await downloadTicketAttachment(`/api/tickets/${currentTicket.id}/attachment`, currentTicket.attachment_name || `chung_tu_${currentTicket.id}`);
        } catch (err) {
          if (err && err.status === 401) return;
          const msg = err?.message || "Không thể tải chứng từ đính kèm.";
          if (attErrEl) attErrEl.textContent = msg;
          showToast(msg, "error");
        } finally {
          dlAttBtn.disabled = false;
          dlAttBtn.textContent = originalText;
        }
      };
    }

    const supplementForm = document.getElementById("tk-supplement-form");
    if (supplementForm) {
      const sendBtn = document.getElementById("tk-supplement-submit");
      supplementForm.onsubmit = async (e) => {
        e.preventDefault();
        if (sendBtn.disabled) return;
        clearFormErrors(supplementForm);
        sendBtn.disabled = true;
        sendBtn.textContent = "Đang gửi...";
        try {
          const file = document.getElementById("tk-supplement-file").files[0];
          const out = await apiRequest(`/api/tickets/${currentTicket.id}/supplement`, {
            method: "POST",
            body: {
              content: supplementForm.content.value,
              attachment_name: file ? file.name : null,
              attachment_data_b64: file ? await readFileAsBase64(file) : null,
            },
          });
          closeModal();
          showToast(out.message, "success");
          loadTickets();
        } catch (err) {
          if (err && err.status === 401) return;
          showFormError(supplementForm, err?.message || "Không thể gửi thông tin bổ sung.", err?.field);
        } finally {
          sendBtn.disabled = false;
          sendBtn.textContent = "Gửi bổ sung";
        }
      };
    }

    const pForm = document.getElementById("tk-process-form");
    const submitBtn = document.getElementById("tk-process-submit");
    const statusWrap = document.getElementById("tk-status-badge-wrap");
    const proposedWrap = document.getElementById("tk-proposed-wrap");
    const responseWrap = document.getElementById("tk-response-wrap");
    const conflictAlert = document.getElementById("tk-conflict-alert");
    const forceWrap = document.getElementById("tk-force-wrap");

    function syncApplyControls() {
      if (!pForm) return;
      const approved = pForm.decision.value === "APPROVED";
      const applyChk = pForm.querySelector('input[name="apply_changes"]');
      const forceChk = pForm.querySelector('input[name="force_overwrite"]');
      if (applyChk) {
        applyChk.disabled = !approved;
      }
      if (forceChk) {
        const allowForce = approved && (!applyChk || applyChk.checked);
        forceChk.disabled = !allowForce;
        if (!allowForce) forceChk.checked = false;
      }
    }

    function showConflictGuidance(message, { refreshed = false, finalized = false } = {}) {
      if (!conflictAlert) return;
      conflictAlert.hidden = false;
      conflictAlert.className = `banner ${finalized ? "banner-info" : "banner-warning"}`;
      conflictAlert.dataset.conflictState = finalized ? "finalized" : "conflict";
      const guideText = finalized
        ? "Yêu cầu này đã được xử lý bởi một quản trị viên khác. Trạng thái và phản hồi mới nhất từ máy chủ đã được hiển thị bên trên."
        : refreshed
          ? "Bảng đối chiếu Cũ / Mới / Hiện tại đã được cập nhật từ máy chủ. Vui lòng kiểm tra lại giá trị hiện tại và đánh dấu xác nhận ghi đè nếu vẫn muốn phê duyệt."
          : "Bảng đối chiếu Cũ / Mới / Hiện tại được giữ nguyên để bạn kiểm tra. Hãy nhấn \"Tải lại dữ liệu mới nhất\" trước khi thử lại.";
      conflictAlert.innerHTML = `
        <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
          <div>
            <strong>${escapeHtml(finalized ? "Yêu cầu đã được xử lý trước đó" : "Xung đột dữ liệu (409)")}:</strong>
            <div style="margin-top:4px;">${escapeHtml(message)}</div>
            <div style="margin-top:4px;font-size:13px;">${escapeHtml(guideText)}</div>
          </div>
          ${finalized ? "" : `<button type="button" class="btn btn-outline btn-sm" id="tk-reload-detail-btn">Tải lại dữ liệu mới nhất</button>`}
        </div>
      `;
      const reloadBtn = document.getElementById("tk-reload-detail-btn");
      if (reloadBtn) {
        reloadBtn.onclick = () => reloadTicketDetail({ fromConflictMessage: message });
      }
    }

    async function reloadTicketDetail({ fromConflictMessage = "" } = {}) {
      const reloadBtn = document.getElementById("tk-reload-detail-btn");
      if (reloadBtn) {
        reloadBtn.disabled = true;
        reloadBtn.textContent = "Đang tải lại...";
      }
      try {
        const latest = await apiRequest(`/api/tickets/${currentTicket.id}`);
        currentTicket = latest.ticket;
        if (statusWrap) statusWrap.innerHTML = renderBadge(currentTicket.status);
        if (proposedWrap) proposedWrap.innerHTML = renderTicketProposedHtml(currentTicket);
        if (responseWrap) responseWrap.innerHTML = renderTicketResponseHtml(currentTicket);
        if (forceWrap) {
          forceWrap.innerHTML = renderForceOverwriteControl(currentTicket);
        }
        if (!isProcessable(currentTicket)) {
          if (pForm) pForm.hidden = true;
          if (submitBtn) {
            submitBtn.hidden = true;
            submitBtn.disabled = true;
          }
          showConflictGuidance(
            fromConflictMessage || `Trạng thái hiện tại từ máy chủ: ${currentTicket.status}.`,
            { finalized: true }
          );
          loadTickets();
          return;
        }
        syncApplyControls();
        if (fromConflictMessage) {
          showConflictGuidance(fromConflictMessage, { refreshed: true });
        } else if (conflictAlert && !currentTicket.has_conflict) {
          conflictAlert.hidden = true;
          conflictAlert.innerHTML = "";
        } else if (conflictAlert) {
          showConflictGuidance("Hồ sơ gốc đã thay đổi kể từ lúc cư dân gửi yêu cầu.", { refreshed: true });
        }
      } catch (err) {
        if (err && err.status === 401) return;
        showConflictGuidance(
          fromConflictMessage || err?.message || "Không thể tải lại dữ liệu mới nhất từ máy chủ.",
          { refreshed: false }
        );
      } finally {
        const btn = document.getElementById("tk-reload-detail-btn");
        if (btn) {
          btn.disabled = false;
          btn.textContent = "Tải lại dữ liệu mới nhất";
        }
      }
    }

    if (pForm) {
      pForm.decision.addEventListener("change", syncApplyControls);
      const applyChkInit = pForm.querySelector('input[name="apply_changes"]');
      if (applyChkInit) {
        applyChkInit.addEventListener("change", syncApplyControls);
      }
      syncApplyControls();

      pForm.onsubmit = async (e) => {
        e.preventDefault();
        if (submitBtn && submitBtn.disabled) return;
        clearFormErrors(pForm);
        const applyChk = pForm.querySelector('input[name="apply_changes"]');
        const forceChk = pForm.querySelector('input[name="force_overwrite"]');
        const applyChanges = Boolean(applyChk ? applyChk.checked : true);
        const forceOverwrite = Boolean(forceChk ? forceChk.checked : false);

        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.textContent = "Đang xử lý...";
        }
        try {
          const out = await apiRequest(`/api/tickets/${currentTicket.id}/process`, {
            method: "POST",
            body: {
              decision: pForm.decision.value,
              response: pForm.response.value,
              apply_changes: applyChanges,
              force_overwrite: forceOverwrite,
            },
          });
          currentTicket = out.ticket || currentTicket;
          closeModal();
          showToast(out.message || "Đã xử lý và phản hồi yêu cầu.", "success");
          loadTickets();
        } catch (err) {
          if (err && err.status === 401) return;
          if (err && err.status === 409) {
            clearFormErrors(pForm);
            await reloadTicketDetail({ fromConflictMessage: err.message });
          } else {
            showFormError(pForm, err.message, err.field);
          }
        } finally {
          if (submitBtn && !submitBtn.hidden) {
            submitBtn.disabled = false;
            submitBtn.textContent = "Xác nhận xử lý";
          }
        }
      };
    }
  }

  async function openCreateTicketModal() {
    let resList;
    let invList;
    let hhDetail;
    try {
      [resList, invList, hhDetail] = await Promise.all([
        apiRequest("/api/residents?page_size=100"),
        apiRequest("/api/invoices?page_size=50"),
        user.household_id ? apiRequest(`/api/households/${user.household_id}`) : Promise.resolve({ household: null }),
      ]);
    } catch (err) {
      if (err && err.status === 401) return;
      showToast(err?.message || "Không thể tải dữ liệu biểu mẫu gửi yêu cầu.", "error");
      return;
    }
    const members = resList.items;
    const invoices = invList.items;
    const hh = hhDetail.household;

    openModal({
      title: "Gửi Yêu cầu / Phản ánh tới Ban Quản trị (UC008)",
      bodyHtml: `
        <form id="tk-create-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Loại yêu cầu <span class="req">*</span></label>
            <select name="type" id="tk-create-type">
              <option value="NHAN_KHAU">Thêm / sửa thông tin nhân khẩu</option>
              <option value="TAM_TRU_TAM_VANG">Đăng ký tạm trú / tạm vắng</option>
              <option value="HO_CAN_HO">Cập nhật thông tin hộ / căn hộ</option>
              <option value="SAI_PHI">Phản ánh sai sót phí / công nợ</option>
              <option value="KHAC">Yêu cầu / Phản ánh khác</option>
            </select>
          </div>
          <div class="form-group">
            <label>Tiêu đề <span class="req">*</span></label>
            <input name="title" type="text" placeholder="Ví dụ: Đề nghị thêm hoặc sửa thông tin nhân khẩu" required />
            <span class="field-error" data-error-for="title"></span>
          </div>
          <div class="form-group">
            <label>Nội dung chi tiết <span class="req">*</span></label>
            <textarea name="content" rows="3" placeholder="Mô tả chi tiết nội dung yêu cầu..." required></textarea>
            <span class="field-error" data-error-for="content"></span>
          </div>

          <!-- Khối nhập liệu cấu trúc Maker-Checker cho NHAN_KHAU (Thêm hoặc Sửa) -->
          <div id="tk-prop-resident" class="card" style="padding:12px;background:var(--surface-alt);">
            <div class="form-grid-2" style="margin-bottom:8px;">
              <div class="form-group">
                <label>Hành động nhân khẩu</label>
                <select name="res_mode" id="tk-res-mode">
                  <option value="ADD_RESIDENT">Thêm nhân khẩu mới</option>
                  ${members.length ? `<option value="UPDATE_RESIDENT">Sửa thông tin nhân khẩu hiện có</option>` : ""}
                </select>
              </div>
              <div class="form-group" id="tk-edit-res-wrap" hidden>
                <label>Chọn nhân khẩu cần sửa</label>
                <select name="edit_resident_id" id="tk-edit-res-sel">
                  ${members.map((m) => `<option value="${m.id}">${escapeHtml(m.full_name)} (${escapeHtml(m.relationship || "")})</option>`).join("")}
                </select>
              </div>
            </div>
            <div class="form-grid-2">
              <div class="form-group">
                <label>Họ và tên <span class="req">*</span></label>
                <input name="proposed_full_name" type="text" placeholder="Nguyễn Thị Hoa" />
                <span class="field-error" data-error-for="proposed_full_name"></span>
              </div>
              <div class="form-group">
                <label>Ngày sinh <span class="req">*</span></label>
                <input name="proposed_date_of_birth" type="date" />
                <span class="field-error" data-error-for="proposed_date_of_birth"></span>
              </div>
            </div>
            <div class="form-grid-3" style="margin-top:8px;">
              <div class="form-group">
                <label>Giới tính</label>
                <select name="proposed_gender"><option value="Nữ">Nữ</option><option value="Nam">Nam</option></select>
              </div>
              <div class="form-group">
                <label>CCCD (12 số nếu ≥14 tuổi)</label>
                <input name="proposed_id_number" type="text" maxlength="12" placeholder="001190001234" />
                <span class="field-error" data-error-for="proposed_id_number"></span>
              </div>
              <div class="form-group">
                <label>Quan hệ với chủ hộ</label>
                <input name="proposed_relationship" type="text" value="Thành viên" />
              </div>
            </div>
          </div>

          <!-- Khối nhập liệu cấu trúc cho TAM_TRU_TAM_VANG -->
          <div id="tk-prop-residence" class="card" style="padding:12px;background:var(--surface-alt);" hidden>
            <div class="fw-600" style="margin-bottom:8px;">Thông tin đăng ký Tạm trú / Tạm vắng</div>
            <div class="form-grid-2">
              <div class="form-group">
                <label>Thành viên trong hộ <span class="req">*</span></label>
                <select name="proposed_resident_id">
                  ${members.map((m) => `<option value="${m.id}">${escapeHtml(m.full_name)} (${escapeHtml(m.relationship || "")})</option>`).join("")}
                </select>
                <span class="field-error" data-error-for="proposed_resident_id"></span>
              </div>
              <div class="form-group">
                <label>Loại đăng ký</label>
                <select name="proposed_type">
                  <option value="TAM_TRU">Tạm trú</option>
                  <option value="TAM_VANG">Tạm vắng</option>
                </select>
              </div>
            </div>
            <div class="form-grid-2" style="margin-top:8px;">
              <div class="form-group">
                <label>Từ ngày <span class="req">*</span></label>
                <input name="proposed_from_date" type="date" />
                <span class="field-error" data-error-for="proposed_from_date"></span>
              </div>
              <div class="form-group">
                <label>Đến ngày <span class="req">*</span></label>
                <input name="proposed_to_date" type="date" />
                <span class="field-error" data-error-for="proposed_to_date"></span>
              </div>
            </div>
            <div class="form-group" style="margin-top:8px;">
              <label>Địa chỉ tạm trú / nơi đến</label>
              <input name="proposed_address" type="text" placeholder="Ví dụ: Căn 1201 BlueMoon hoặc nơi tạm vắng..." />
            </div>
          </div>

          <!-- Khối cập nhật hộ / căn hộ -->
          <div id="tk-prop-household" class="card" style="padding:12px;background:var(--surface-alt);" hidden>
            <div class="fw-600" style="margin-bottom:8px;">Đề xuất cập nhật thông tin hộ gia đình</div>
            <div class="form-grid-2">
              <div class="form-group">
                <label>Số điện thoại liên hệ mới</label>
                <input name="proposed_phone" type="text" value="${escapeHtml(hh?.phone || "")}" placeholder="0912345678" />
                <span class="field-error" data-error-for="proposed_phone"></span>
              </div>
              <div class="form-group">
                <label>Chủ hộ đại diện</label>
                <select name="proposed_head_id">
                  ${members.map((m) => `<option value="${m.id}" ${hh && hh.head_resident_id === m.id ? "selected" : ""}>${escapeHtml(m.full_name)}</option>`).join("")}
                </select>
              </div>
            </div>
          </div>

          <!-- Khối chọn khoản thu bị phản ánh sai phí -->
          <div id="tk-prop-fee" class="card" style="padding:12px;background:var(--surface-alt);" hidden>
            <div class="form-group">
              <label>Chọn khoản thu / hóa đơn liên quan</label>
              <select name="proposed_invoice_id">
                <option value="">-- Không gắn hóa đơn cụ thể --</option>
                ${invoices.map((i) => `<option value="${i.id}">${formatBillingMonth(i.billing_month)} — ${escapeHtml(i.fee_name)} (${formatVnd(i.amount)} đ)</option>`).join("")}
              </select>
            </div>
          </div>

          <!-- Đính kèm chứng từ (UC008, SRS §3.21.4) -->
          <div class="form-group">
            <label>Đính kèm chứng từ (JPG, PNG, PDF — tối đa 5 MB, tùy chọn)</label>
            <input type="file" id="tk-att-file" accept=".jpg,.jpeg,.png,.pdf" />
            <span class="field-error" data-error-for="attachment"></span>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="tk-cr-cancel">Hủy</button>
        <button type="submit" form="tk-create-form" class="btn btn-primary" id="tk-cr-submit">Gửi yêu cầu</button>
      `,
    });

    document.getElementById("tk-cr-cancel").onclick = closeModal;
    const form = document.getElementById("tk-create-form");
    const createSubmitBtn = document.getElementById("tk-cr-submit");
    const typeSel = document.getElementById("tk-create-type");
    const boxRes = document.getElementById("tk-prop-resident");
    const boxRec = document.getElementById("tk-prop-residence");
    const boxHh = document.getElementById("tk-prop-household");
    const boxFee = document.getElementById("tk-prop-fee");
    const resModeSel = document.getElementById("tk-res-mode");
    const editResWrap = document.getElementById("tk-edit-res-wrap");
    const editResSel = document.getElementById("tk-edit-res-sel");

    let attName = null;
    let attB64 = null;
    document.getElementById("tk-att-file").addEventListener("change", async (e) => {
      const f = e.target.files[0];
      if (!f) {
        attName = null;
        attB64 = null;
        return;
      }
      try {
        attName = f.name;
        attB64 = await readFileAsBase64(f);
      } catch (err) {
        attName = null;
        attB64 = null;
        showFormError(form, err?.message || "Không thể đọc tệp chứng từ đã chọn.", "attachment");
      }
    });

    const prefillMember = () => {
      if (resModeSel.value !== "UPDATE_RESIDENT") return;
      const m = members.find((x) => String(x.id) === String(editResSel.value));
      if (!m) return;
      form.proposed_full_name.value = m.full_name || "";
      form.proposed_date_of_birth.value = m.date_of_birth || "";
      form.proposed_gender.value = m.gender || "Nam";
      form.proposed_id_number.value = m.id_number || "";
      form.proposed_relationship.value = m.relationship || "";
    };

    const syncBoxes = () => {
      const v = typeSel.value;
      boxRes.hidden = v !== "NHAN_KHAU";
      boxRec.hidden = v !== "TAM_TRU_TAM_VANG";
      boxHh.hidden = v !== "HO_CAN_HO";
      boxFee.hidden = v !== "SAI_PHI";
      editResWrap.hidden = resModeSel.value !== "UPDATE_RESIDENT";
      prefillMember();
    };
    typeSel.onchange = syncBoxes;
    resModeSel.onchange = syncBoxes;
    editResSel.onchange = prefillMember;
    syncBoxes();

    form.onsubmit = async (e) => {
      e.preventDefault();
      if (createSubmitBtn && createSubmitBtn.disabled) return;
      clearFormErrors(form);
      if (createSubmitBtn) {
        createSubmitBtn.disabled = true;
        createSubmitBtn.textContent = "Đang gửi...";
      }
      try {
        const t = form.type.value;
        let proposed_data = null;
        if (t === "NHAN_KHAU") {
          proposed_data = {
            action: resModeSel.value,
            resident_id: resModeSel.value === "UPDATE_RESIDENT" ? form.edit_resident_id.value : undefined,
            full_name: form.proposed_full_name.value,
            date_of_birth: form.proposed_date_of_birth.value,
            gender: form.proposed_gender.value,
            id_number: form.proposed_id_number.value,
            relationship: form.proposed_relationship.value,
          };
        } else if (t === "TAM_TRU_TAM_VANG") {
          proposed_data = {
            action: "REGISTER_RESIDENCE",
            resident_id: form.proposed_resident_id.value,
            type: form.proposed_type.value,
            from_date: form.proposed_from_date.value,
            to_date: form.proposed_to_date.value,
            address: form.proposed_address.value,
            reason: form.content.value,
          };
        } else if (t === "HO_CAN_HO") {
          proposed_data = {
            action: "UPDATE_HOUSEHOLD",
            phone: form.proposed_phone.value,
            head_resident_id: form.proposed_head_id.value,
          };
        } else if (t === "SAI_PHI" && form.proposed_invoice_id.value) {
          proposed_data = {
            action: "DISPUTE_FEE",
            invoice_id: form.proposed_invoice_id.value,
          };
        }
        const out = await apiRequest("/api/tickets", {
          method: "POST",
          body: {
            type: t,
            title: form.title.value,
            content: form.content.value,
            proposed_data,
            attachment_name: attName,
            attachment_data_b64: attB64,
          },
        });
        closeModal();
        showToast(out.message || "Đã gửi yêu cầu tới Ban Quản trị.", "success");
        loadTickets();
      } catch (err) {
        if (err && err.status === 401) return;
        showFormError(form, err.message, err.field);
      } finally {
        if (createSubmitBtn) {
          createSubmitBtn.disabled = false;
          createSubmitBtn.textContent = "Gửi yêu cầu";
        }
      }
    };
  }

  document.getElementById("tk-search").addEventListener(
    "input",
    debounce((e) => {
      state.keyword = e.target.value;
      state.page = 1;
      loadTickets();
    })
  );
  document.getElementById("tk-type").addEventListener("change", (e) => {
    state.type = e.target.value;
    state.page = 1;
    loadTickets();
  });
  document.getElementById("tk-status").addEventListener("change", (e) => {
    state.status = e.target.value;
    state.page = 1;
    loadTickets();
  });
  const createBtn = document.getElementById("tk-create-btn");
  if (createBtn) createBtn.onclick = openCreateTicketModal;

  await loadTickets();
}
