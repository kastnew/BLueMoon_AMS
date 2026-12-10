/**
 * Màn hình Thông báo Điện tử & Nội quy chung cư (UC017 - UC018)
 */

import { apiRequest, buildQuery } from "../api.js";
import {
  clearFormErrors,
  closeModal,
  debounce,
  escapeHtml,
  formatDateTime,
  notiTypeLabel,
  openConfirm,
  openModal,
  renderBadge,
  renderPagination,
  showFormError,
  showToast,
} from "../utils.js";

export async function renderNotificationsView(container, { user }) {
  const isAdmin = user.role === "ADMIN_BQT";
  const state = { scope: isAdmin ? "manage" : "inbox", type: "", keyword: "", page: 1 };

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-filters">
          ${
            isAdmin
              ? `<div class="form-group">
                  <label>Chế độ xem</label>
                  <select id="noti-scope">
                    <option value="manage">Quản lý tất cả thông báo &amp; nội quy</option>
                    <option value="inbox">Hộp thư đến của BQT</option>
                  </select>
                </div>`
              : ""
          }
          <div class="form-group" style="min-width:220px;">
            <label>Tìm kiếm tiêu đề / nội dung</label>
            <input type="text" id="noti-search" placeholder="Nhập từ khóa..." />
          </div>
          <div class="form-group">
            <label>Phân loại</label>
            <select id="noti-type">
              <option value="">Tất cả</option>
              <option value="NOI_QUY">Nội quy chung cư</option>
              <option value="THONG_BAO">Thông báo chung</option>
              <option value="PHAT_HANH_PHI">Thông báo phí</option>
              <option value="NHAC_NO">Nhắc nợ</option>
              <option value="XAC_NHAN_THANH_TOAN">Xác nhận thanh toán</option>
              <option value="KET_QUA_TICKET">Kết quả Ticket</option>
              ${isAdmin ? `<option value="CANH_BAO">Cảnh báo bảo mật</option>` : ""}
            </select>
          </div>
        </div>
        <div class="toolbar-actions">
          ${isAdmin ? `<button type="button" class="btn btn-primary" id="noti-add-btn">+ Soạn Thông báo / Nội quy</button>` : ""}
        </div>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Phân loại</th>
              <th>Tiêu đề &amp; Tóm tắt</th>
              <th>Đối tượng nhận</th>
              <th>Ngày công bố</th>
              <th>Trạng thái</th>
              <th style="text-align:right;">Thao tác</th>
            </tr>
          </thead>
          <tbody id="noti-tbody"></tbody>
        </table>
      </div>
      <div class="pagination" id="noti-pagination"></div>
    </div>
  `;

  async function loadNotis() {
    const res = await apiRequest(`/api/notifications${buildQuery({ ...state, page_size: 12 })}`);
    const tbody = document.getElementById("noti-tbody");
    tbody.innerHTML = res.items.length
      ? res.items
          .map(
            (n) => `
        <tr>
          <td><span class="badge ${n.type === "CANH_BAO" ? "badge-danger" : "badge-info"}">${escapeHtml(notiTypeLabel(n.type))}</span></td>
          <td>
            <div class="fw-600">${escapeHtml(n.title)}</div>
            <div class="muted" style="font-size:12px;">${escapeHtml(n.content.slice(0, 95))}${n.content.length > 95 ? "..." : ""}</div>
          </td>
          <td class="mono">${escapeHtml(n.target_group)}</td>
          <td>${formatDateTime(n.created_at)}</td>
          <td>${renderBadge(n.status)}</td>
          <td>
            <div class="row-actions">
              <button type="button" class="btn btn-outline btn-sm" data-noti-read='${escapeHtml(JSON.stringify(n))}'>Đọc</button>
              ${isAdmin ? `<button type="button" class="btn btn-outline btn-sm" data-noti-edit='${escapeHtml(JSON.stringify(n))}'>Sửa</button>` : ""}
              ${isAdmin && n.status !== "REVOKED" ? `<button type="button" class="btn btn-danger btn-sm" data-noti-rev="${n.id}">Thu hồi</button>` : ""}
            </div>
          </td>
        </tr>`
          )
          .join("")
      : `<tr><td colspan="6" class="empty-state">Không có thông báo hoặc nội quy nào.</td></tr>`;

    tbody.querySelectorAll("[data-noti-read]").forEach((btn) => {
      btn.onclick = () => {
        const n = JSON.parse(btn.dataset.notiRead);
        openModal({
          title: n.title,
          bodyHtml: `
            <div style="display:flex;justify-content:space-between;margin-bottom:10px;">
              <span class="badge badge-info">${escapeHtml(notiTypeLabel(n.type))}</span>
              <span class="muted">${formatDateTime(n.created_at)}</span>
            </div>
            <div style="padding:14px;background:var(--surface-alt);border:1px solid var(--border);border-radius:8px;white-space:pre-wrap;line-height:1.6;">${escapeHtml(n.content)}</div>
            <div class="muted" style="margin-top:10px;font-size:12px;">Người phát hành: ${escapeHtml(n.publisher_name || "Hệ thống tự động")}</div>
          `,
          footerHtml: `<button type="button" class="btn btn-primary" id="noti-read-close">Đóng</button>`,
        });
        document.getElementById("noti-read-close").onclick = closeModal;
      };
    });

    tbody.querySelectorAll("[data-noti-edit]").forEach((btn) => {
      btn.onclick = () => openNotiFormModal(JSON.parse(btn.dataset.notiEdit));
    });
    tbody.querySelectorAll("[data-noti-rev]").forEach((btn) => {
      btn.onclick = async () => {
        const ok = await openConfirm({
          title: "Thu hồi thông báo",
          message: "Thông báo bị thu hồi sẽ không còn hiển thị cho cư dân nhưng vẫn được lưu lịch sử. Tiếp tục?",
          danger: true,
        });
        if (!ok) return;
        try {
          const out = await apiRequest(`/api/notifications/${btn.dataset.notiRev}/revoke`, { method: "POST" });
          showToast(out.message, "success");
          loadNotis();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    });

    renderPagination(document.getElementById("noti-pagination"), {
      page: res.page,
      pageSize: res.page_size,
      total: res.total,
      onPageChange: (p) => {
        state.page = p;
        loadNotis();
      },
    });
  }

  function openNotiFormModal(noti) {
    openModal({
      title: noti ? "Chỉnh sửa Thông báo / Nội quy" : "Soạn & Phát hành Thông báo / Nội quy",
      bodyHtml: `
        <form id="noti-modal-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Tiêu đề <span class="req">*</span></label>
            <input name="title" type="text" value="${escapeHtml(noti?.title || "")}" required />
            <span class="field-error" data-error-for="title"></span>
          </div>
          <div class="form-grid-3">
            <div class="form-group">
              <label>Loại nội dung</label>
              <select name="type">
                <option value="THONG_BAO" ${noti?.type === "THONG_BAO" ? "selected" : ""}>Thông báo chung</option>
                <option value="NOI_QUY" ${noti?.type === "NOI_QUY" ? "selected" : ""}>Nội quy chung cư</option>
              </select>
            </div>
            <div class="form-group">
              <label>Nhóm nhận</label>
              <select name="target_group">
                <option value="ALL" ${noti?.target_group === "ALL" ? "selected" : ""}>Toàn bộ hệ thống (ALL)</option>
                <option value="CU_DAN" ${noti?.target_group === "CU_DAN" ? "selected" : ""}>Tất cả Cư dân</option>
                <option value="THU_QUY" ${noti?.target_group === "THU_QUY" ? "selected" : ""}>Thủ quỹ / Kế toán</option>
                <option value="ADMIN_BQT" ${noti?.target_group === "ADMIN_BQT" ? "selected" : ""}>Ban Quản trị</option>
              </select>
            </div>
            <div class="form-group">
              <label>Trạng thái</label>
              <select name="status">
                <option value="PUBLISHED" ${noti?.status === "PUBLISHED" ? "selected" : ""}>Phát hành ngay</option>
                <option value="DRAFT" ${noti?.status === "DRAFT" ? "selected" : ""}>Lưu bản nháp</option>
              </select>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Hiệu lực từ ngày (tùy chọn)</label>
              <input name="effective_from" type="date" value="${escapeHtml(noti?.effective_from || "")}" />
              <span class="field-error" data-error-for="effective_from"></span>
            </div>
            <div class="form-group">
              <label>Hết hiệu lực ngày (tự ẩn sau ngày này)</label>
              <input name="effective_to" type="date" value="${escapeHtml(noti?.effective_to || "")}" />
              <span class="field-error" data-error-for="effective_to"></span>
            </div>
          </div>
          <div class="form-group">
            <label>Nội dung chi tiết <span class="req">*</span></label>
            <textarea name="content" rows="5" required>${escapeHtml(noti?.content || "")}</textarea>
            <span class="field-error" data-error-for="content"></span>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="noti-cancel-btn">Hủy</button>
        <button type="submit" form="noti-modal-form" class="btn btn-primary">${noti ? "Lưu cập nhật" : "Lưu &amp; Phát hành"}</button>
      `,
    });
    document.getElementById("noti-cancel-btn").onclick = closeModal;
    const form = document.getElementById("noti-modal-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const payload = {
          title: form.title.value,
          type: form.type.value,
          target_group: form.target_group.value,
          status: form.status.value,
          effective_from: form.effective_from.value || null,
          effective_to: form.effective_to.value || null,
          content: form.content.value,
        };
        if (noti) {
          await apiRequest(`/api/notifications/${noti.id}`, { method: "PUT", body: payload });
        } else {
          await apiRequest("/api/notifications", { method: "POST", body: payload });
        }
        closeModal();
        showToast("Đã lưu thông báo.", "success");
        loadNotis();
      } catch (err) {
        showFormError(form, err.message, err.field);
      }
    };
  }

  const scopeSel = document.getElementById("noti-scope");
  if (scopeSel) {
    scopeSel.addEventListener("change", (e) => {
      state.scope = e.target.value;
      state.page = 1;
      loadNotis();
    });
  }
  document.getElementById("noti-search").addEventListener(
    "input",
    debounce((e) => {
      state.keyword = e.target.value;
      state.page = 1;
      loadNotis();
    })
  );
  document.getElementById("noti-type").addEventListener("change", (e) => {
    state.type = e.target.value;
    state.page = 1;
    loadNotis();
  });
  const addBtn = document.getElementById("noti-add-btn");
  if (addBtn) addBtn.onclick = () => openNotiFormModal(null);

  await loadNotis();
}
