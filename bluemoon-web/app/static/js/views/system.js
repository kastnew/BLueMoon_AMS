/**
 * Màn hình Nhật ký Hoạt động, Cảnh báo Bảo mật & Sao lưu / Phục hồi Dữ liệu (UC019 - UC020)
 */

import { apiRequest, buildQuery, downloadFile } from "../api.js";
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

export async function renderSystemView(container) {
  const state = {
    tab: "audit",
    audit: { keyword: "", action: "", is_alert: "", from_date: "", to_date: "", page: 1 },
  };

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
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:210px;">
              <label>Tìm tài khoản / đối tượng / kết quả</label>
              <input type="text" id="au-search" value="${escapeHtml(state.audit.keyword)}" placeholder="admin_bqt, receipt:, user:..." />
            </div>
            <div class="form-group">
              <label>Hành động</label>
              <select id="au-action"><option value="">Tất cả</option></select>
            </div>
            <div class="form-group">
              <label>Mức độ</label>
              <select id="au-alert">
                <option value="">Tất cả</option>
                <option value="1" ${state.audit.is_alert === "1" ? "selected" : ""}>Chỉ cảnh báo bất thường</option>
                <option value="0" ${state.audit.is_alert === "0" ? "selected" : ""}>Thao tác thông thường</option>
              </select>
            </div>
            <div class="form-group">
              <label>Từ ngày</label>
              <input type="date" id="au-from" value="${escapeHtml(state.audit.from_date)}" />
            </div>
            <div class="form-group">
              <label>Đến ngày</label>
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

    async function loadLogs() {
      const res = await apiRequest(`/api/audit-logs${buildQuery({ ...state.audit, page_size: 15 })}`);
      const actionSel = document.getElementById("au-action");
      const currentAct = state.audit.action;
      actionSel.innerHTML =
        `<option value="">Tất cả</option>` +
        res.actions.map((a) => `<option value="${escapeHtml(a)}" ${a === currentAct ? "selected" : ""}>${escapeHtml(a)}</option>`).join("");

      document.getElementById("audit-alert-banner").innerHTML =
        res.alert_count > 0
          ? `<div class="banner banner-danger" style="margin-bottom:12px;">Phát hiện <strong>${res.alert_count}</strong> sự kiện cảnh báo truy cập bất thường / khóa tài khoản trong nhật ký.</div>`
          : "";

      const tbody = document.getElementById("au-tbody");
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

      renderPagination(document.getElementById("au-pagination"), {
        page: res.page,
        pageSize: res.page_size,
        total: res.total,
        onPageChange: (p) => {
          state.audit.page = p;
          loadLogs();
        },
      });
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
        <button type="submit" form="ack-form" class="btn btn-primary">Lưu ghi nhận</button>
      `,
    });
    document.getElementById("ack-cancel").onclick = closeModal;
    const form = document.getElementById("ack-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const res = await apiRequest(`/api/audit-logs/${logId}/acknowledge`, {
          method: "POST",
          body: { note: form.note.value },
        });
        closeModal();
        showToast(res.message, "success");
        onDone();
      } catch (err) {
        showFormError(form, err.message, err.field);
      }
    };
  }

  async function renderBackupTab() {
    const res = await apiRequest("/api/backups");
    bodyEl.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Quản lý Sao lưu &amp; Phục hồi Cơ sở dữ liệu (UC020)</h3>
            <p class="card-subtitle">Tạo bản sao nóng SQLite, kiểm tra mã băm toàn vẹn (SHA-256 + integrity_check) và phục hồi an toàn</p>
          </div>
          <button type="button" class="btn btn-primary" id="bk-create-btn">+ Tạo bản sao lưu thủ công</button>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Mã</th>
                <th>Tên tệp sao lưu</th>
                <th>Loại</th>
                <th class="num">Dung lượng</th>
                <th>Người tạo</th>
                <th>Thời gian</th>
                <th>Trạng thái</th>
                <th style="text-align:right;">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              ${
                res.items.length
                  ? res.items
                      .map(
                        (b) => `
                  <tr>
                    <td class="mono">#${b.id}</td>
                    <td class="mono fw-600">${escapeHtml(b.file_name)}</td>
                    <td><span class="badge badge-info">${escapeHtml(b.type)}</span></td>
                    <td class="num">${(Number(b.size_bytes || 0) / 1024).toFixed(1)} KB</td>
                    <td>${escapeHtml(b.created_by_name || "Hệ thống")}</td>
                    <td>${formatDateTime(b.created_at)}</td>
                    <td>${renderBadge(b.status)}</td>
                    <td>
                      <div class="row-actions">
                        <button type="button" class="btn btn-outline btn-sm" data-bk-verify="${b.id}">Kiểm tra</button>
                        <button type="button" class="btn btn-outline btn-sm" data-bk-dl="${b.id}">Tải về</button>
                        <button type="button" class="btn btn-warning btn-sm" data-bk-restore="${b.id}" data-bk-name="${escapeHtml(b.file_name)}">Phục hồi</button>
                      </div>
                    </td>
                  </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="8" class="empty-state">Chưa có bản sao lưu nào.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("bk-create-btn").onclick = async () => {
      try {
        const out = await apiRequest("/api/backups", { method: "POST", body: { type: "MANUAL" } });
        showToast(out.message, "success");
        renderBackupTab();
      } catch (err) {
        showToast(err.message, "error");
      }
    };

    bodyEl.querySelectorAll("[data-bk-verify]").forEach((btn) => {
      btn.onclick = async () => {
        try {
          const out = await apiRequest(`/api/backups/${btn.dataset.bkVerify}/verify`, { method: "POST" });
          showToast(out.message, out.backup.status === "VERIFIED" ? "success" : "error");
          renderBackupTab();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    });

    bodyEl.querySelectorAll("[data-bk-dl]").forEach((btn) => {
      btn.onclick = () => downloadFile(`/api/backups/${btn.dataset.bkDl}/download`);
    });

    bodyEl.querySelectorAll("[data-bk-restore]").forEach((btn) => {
      btn.onclick = async () => {
        const ok = await openConfirm({
          title: "Xác nhận Phục hồi Cơ sở dữ liệu",
          message: `Hệ thống sẽ tạo bản sao an toàn hiện tại rồi khôi phục dữ liệu từ <strong>${escapeHtml(btn.dataset.bkName)}</strong>. Bạn chắc chắn muốn tiếp tục?`,
          confirmText: "Tiến hành phục hồi",
          danger: true,
        });
        if (!ok) return;
        try {
          const out = await apiRequest(`/api/backups/${btn.dataset.bkRestore}/restore`, { method: "POST" });
          showToast(out.message, "success");
          renderBackupTab();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    });
  }

  await renderTab();
}
