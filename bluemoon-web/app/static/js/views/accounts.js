/**
 * Màn hình Quản lý Tài khoản & Phân quyền (UC001, UC004) + Hồ sơ cá nhân & Đổi mật khẩu (UC003)
 */

import { apiRequest, buildQuery } from "../api.js";
import {
  ROLE_LABELS,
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

export async function renderAccountsView(container) {
  const state = { keyword: "", role: "", status: "", page: 1 };

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-filters">
          <div class="form-group" style="min-width:220px;">
            <label>Tìm theo tên đăng nhập / họ tên / hộ</label>
            <input type="text" id="acc-search" placeholder="Nhập từ khóa..." />
          </div>
          <div class="form-group">
            <label>Vai trò</label>
            <select id="acc-role">
              <option value="">Tất cả</option>
              <option value="ADMIN_BQT">Ban Quản trị</option>
              <option value="THU_QUY">Thủ quỹ / Kế toán</option>
              <option value="CU_DAN">Cư dân / Chủ hộ</option>
            </select>
          </div>
          <div class="form-group">
            <label>Trạng thái</label>
            <select id="acc-status">
              <option value="">Tất cả</option>
              <option value="PENDING">Chờ duyệt</option>
              <option value="ACTIVE">Hoạt động</option>
              <option value="LOCKED">Đã khóa</option>
              <option value="DISABLED">Vô hiệu hóa</option>
              <option value="REJECTED">Từ chối</option>
            </select>
          </div>
        </div>
        <div class="toolbar-actions">
          <span id="acc-pending-pill"></span>
          <button type="button" class="btn btn-primary" id="acc-add-btn">+ Tạo tài khoản</button>
        </div>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Tên đăng nhập</th>
              <th>Họ và tên</th>
              <th>Vai trò</th>
              <th>Hộ liên kết</th>
              <th>Liên hệ</th>
              <th>Trạng thái</th>
              <th style="text-align:right;">Thao tác</th>
            </tr>
          </thead>
          <tbody id="acc-tbody"></tbody>
        </table>
      </div>
      <div class="pagination" id="acc-pagination"></div>
    </div>
  `;

  async function loadAccounts() {
    const res = await apiRequest(`/api/accounts${buildQuery({ ...state, page_size: 12 })}`);
    document.getElementById("acc-pending-pill").innerHTML =
      res.pending_count > 0 ? `<span class="badge badge-warning">${res.pending_count} tài khoản chờ duyệt</span>` : "";

    const tbody = document.getElementById("acc-tbody");
    tbody.innerHTML = res.items.length
      ? res.items
          .map(
            (u) => `
        <tr>
          <td class="mono fw-700">${escapeHtml(u.username)}</td>
          <td class="fw-600">${escapeHtml(u.full_name)}</td>
          <td>${escapeHtml(ROLE_LABELS[u.role] || u.role)}</td>
          <td>${u.household_code ? `<span class="mono">${escapeHtml(u.household_code)}</span> (Căn ${escapeHtml(u.apartment_number)})` : "<span class='muted'>—</span>"}</td>
          <td>
            <div>${escapeHtml(u.phone || "—")}</div>
            <div class="muted" style="font-size:12px;">${escapeHtml(u.email || "")}</div>
          </td>
          <td>
            ${renderBadge(u.status)}
            ${u.failed_login_attempts > 0 ? `<div class="muted" style="font-size:11.5px;">Sai MK: ${u.failed_login_attempts}/5</div>` : ""}
          </td>
          <td>
            <div class="row-actions">
              ${
                u.status === "PENDING"
                  ? `<button type="button" class="btn btn-success btn-sm" data-acc-approve='${escapeHtml(JSON.stringify(u))}'>Duyệt</button>
                     <button type="button" class="btn btn-danger btn-sm" data-acc-reject="${u.id}">Từ chối</button>`
                  : `<button type="button" class="btn btn-outline btn-sm" data-acc-edit='${escapeHtml(JSON.stringify(u))}'>Sửa / Mở khóa</button>
                     <button type="button" class="btn btn-danger btn-sm" data-acc-del="${u.id}" data-acc-uname="${escapeHtml(u.username)}">Vô hiệu</button>`
              }
            </div>
          </td>
        </tr>`
          )
          .join("")
      : `<tr><td colspan="7" class="empty-state">Không có tài khoản phù hợp.</td></tr>`;

    tbody.querySelectorAll("[data-acc-approve]").forEach((btn) => {
      btn.onclick = () => openApproveModal(JSON.parse(btn.dataset.accApprove));
    });
    tbody.querySelectorAll("[data-acc-reject]").forEach((btn) => {
      btn.onclick = () => openRejectModal(Number(btn.dataset.accReject));
    });
    tbody.querySelectorAll("[data-acc-edit]").forEach((btn) => {
      btn.onclick = () => openAccountFormModal(JSON.parse(btn.dataset.accEdit));
    });
    tbody.querySelectorAll("[data-acc-del]").forEach((btn) => {
      btn.onclick = async () => {
        const ok = await openConfirm({
          title: "Vô hiệu hóa tài khoản",
          message: `Xác nhận vô hiệu hóa tài khoản <strong>${escapeHtml(btn.dataset.accUname)}</strong>?`,
          danger: true,
        });
        if (!ok) return;
        try {
          const out = await apiRequest(`/api/accounts/${btn.dataset.accDel}`, { method: "DELETE" });
          showToast(out.message, "success");
          loadAccounts();
        } catch (err) {
          showToast(err.message, "error");
        }
      };
    });

    renderPagination(document.getElementById("acc-pagination"), {
      page: res.page,
      pageSize: res.page_size,
      total: res.total,
      onPageChange: (p) => {
        state.page = p;
        loadAccounts();
      },
    });
  }

  async function openApproveModal(u) {
    const hhs = await apiRequest("/api/households?status=ACTIVE&page_size=200");
    const hhOpts =
      `<option value="">-- Không gắn hộ --</option>` +
      hhs.items
        .map(
          (h) =>
            `<option value="${h.id}" ${u.household_id === h.id ? "selected" : ""}>${escapeHtml(h.household_code)} (Căn ${escapeHtml(h.apartment_number)})</option>`
        )
        .join("");
    openModal({
      title: `Phê duyệt đăng ký: ${u.username}`,
      bodyHtml: `
        <form id="acc-app-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="banner banner-info">Người đăng ký: <strong>${escapeHtml(u.full_name)}</strong> • Ngày gửi: ${formatDateTime(u.created_at)}</div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Vai trò cấp phát <span class="req">*</span></label>
              <select name="role">
                <option value="CU_DAN" selected>Cư dân / Chủ hộ</option>
                <option value="THU_QUY">Thủ quỹ / Kế toán</option>
                <option value="ADMIN_BQT">Ban Quản trị</option>
              </select>
            </div>
            <div class="form-group">
              <label>Hộ gia đình liên kết</label>
              <select name="household_id">${hhOpts}</select>
              <span class="field-error" data-error-for="household_id"></span>
            </div>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="acc-app-cancel">Hủy</button>
        <button type="submit" form="acc-app-form" class="btn btn-success">Phê duyệt &amp; Kích hoạt</button>
      `,
    });
    document.getElementById("acc-app-cancel").onclick = closeModal;
    const form = document.getElementById("acc-app-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const res = await apiRequest(`/api/accounts/${u.id}/approve`, {
          method: "POST",
          body: { role: form.role.value, household_id: form.household_id.value || null },
        });
        closeModal();
        showToast(res.message, "success");
        loadAccounts();
      } catch (err) {
        showFormError(form, err.message, err.field);
      }
    };
  }

  function openRejectModal(uid) {
    openModal({
      title: "Từ chối yêu cầu đăng ký tài khoản",
      bodyHtml: `
        <form id="acc-rej-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Lý do từ chối <span class="req">*</span></label>
            <textarea name="reason" rows="3" placeholder="Ví dụ: Không xác minh được thông tin cư trú tại căn hộ..." required></textarea>
            <span class="field-error" data-error-for="reason"></span>
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="acc-rej-cancel">Hủy</button>
        <button type="submit" form="acc-rej-form" class="btn btn-danger">Xác nhận từ chối</button>
      `,
    });
    document.getElementById("acc-rej-cancel").onclick = closeModal;
    const form = document.getElementById("acc-rej-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const res = await apiRequest(`/api/accounts/${uid}/reject`, {
          method: "POST",
          body: { reason: form.reason.value },
        });
        closeModal();
        showToast(res.message, "info");
        loadAccounts();
      } catch (err) {
        showFormError(form, err.message, err.field);
      }
    };
  }

  async function openAccountFormModal(u) {
    const hhs = await apiRequest("/api/households?status=ACTIVE&page_size=200");
    const hhOpts =
      `<option value="">-- Không gắn hộ --</option>` +
      hhs.items
        .map(
          (h) =>
            `<option value="${h.id}" ${u && u.household_id === h.id ? "selected" : ""}>${escapeHtml(h.household_code)} (Căn ${escapeHtml(h.apartment_number)})</option>`
        )
        .join("");

    openModal({
      title: u ? `Cập nhật tài khoản: ${u.username}` : "Tạo tài khoản mới",
      bodyHtml: `
        <form id="acc-modal-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Tên đăng nhập <span class="req">*</span></label>
              <input name="username" type="text" value="${escapeHtml(u?.username || "")}" ${u ? "disabled" : ""} required />
              <span class="field-error" data-error-for="username"></span>
            </div>
            <div class="form-group">
              <label>Họ và tên <span class="req">*</span></label>
              <input name="full_name" type="text" value="${escapeHtml(u?.full_name || "")}" required />
              <span class="field-error" data-error-for="full_name"></span>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Vai trò <span class="req">*</span></label>
              <select name="role">
                <option value="CU_DAN" ${u?.role === "CU_DAN" ? "selected" : ""}>Cư dân / Chủ hộ</option>
                <option value="THU_QUY" ${u?.role === "THU_QUY" ? "selected" : ""}>Thủ quỹ / Kế toán</option>
                <option value="ADMIN_BQT" ${u?.role === "ADMIN_BQT" ? "selected" : ""}>Ban Quản trị</option>
              </select>
            </div>
            <div class="form-group">
              <label>Hộ gia đình (bắt buộc với Cư dân)</label>
              <select name="household_id">${hhOpts}</select>
              <span class="field-error" data-error-for="household_id"></span>
            </div>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Email</label>
              <input name="email" type="email" value="${escapeHtml(u?.email || "")}" />
              <span class="field-error" data-error-for="email"></span>
            </div>
            <div class="form-group">
              <label>Số điện thoại</label>
              <input name="phone" type="tel" value="${escapeHtml(u?.phone || "")}" />
              <span class="field-error" data-error-for="phone"></span>
            </div>
          </div>
          ${
            u
              ? `<div class="form-grid-2">
                  <div class="form-group">
                    <label>Trạng thái (chọn Hoạt động để mở khóa)</label>
                    <select name="status">
                      <option value="ACTIVE" ${u.status === "ACTIVE" ? "selected" : ""}>Hoạt động</option>
                      <option value="LOCKED" ${u.status === "LOCKED" ? "selected" : ""}>Đã khóa</option>
                      <option value="DISABLED" ${u.status === "DISABLED" ? "selected" : ""}>Vô hiệu hóa</option>
                    </select>
                  </div>
                  <div class="form-group">
                    <label>Đặt lại mật khẩu mới (để trống nếu giữ nguyên)</label>
                    <input name="new_password" type="password" placeholder="Tối thiểu 8 ký tự mạnh" />
                    <span class="field-error" data-error-for="new_password"></span>
                  </div>
                </div>`
              : `<div class="form-group">
                  <label>Mật khẩu khởi tạo <span class="req">*</span></label>
                  <input name="password" type="password" placeholder="Ví dụ: BlueMoon@2026" required />
                  <span class="field-error" data-error-for="password"></span>
                </div>`
          }
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="acc-cancel-btn">Hủy</button>
        <button type="submit" form="acc-modal-form" class="btn btn-primary">${u ? "Lưu cập nhật" : "Tạo tài khoản"}</button>
      `,
    });
    document.getElementById("acc-cancel-btn").onclick = closeModal;
    const form = document.getElementById("acc-modal-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        if (u) {
          await apiRequest(`/api/accounts/${u.id}`, {
            method: "PUT",
            body: {
              full_name: form.full_name.value,
              role: form.role.value,
              household_id: form.household_id.value || null,
              email: form.email.value,
              phone: form.phone.value,
              status: form.status.value,
              new_password: form.new_password.value || null,
            },
          });
        } else {
          await apiRequest("/api/accounts", {
            method: "POST",
            body: {
              username: form.username.value,
              full_name: form.full_name.value,
              role: form.role.value,
              household_id: form.household_id.value || null,
              email: form.email.value,
              phone: form.phone.value,
              password: form.password.value,
            },
          });
        }
        closeModal();
        showToast("Đã lưu thông tin tài khoản.", "success");
        loadAccounts();
      } catch (err) {
        showFormError(form, err.message, err.field);
      }
    };
  }

  document.getElementById("acc-search").addEventListener(
    "input",
    debounce((e) => {
      state.keyword = e.target.value;
      state.page = 1;
      loadAccounts();
    })
  );
  document.getElementById("acc-role").addEventListener("change", (e) => {
    state.role = e.target.value;
    state.page = 1;
    loadAccounts();
  });
  document.getElementById("acc-status").addEventListener("change", (e) => {
    state.status = e.target.value;
    state.page = 1;
    loadAccounts();
  });
  document.getElementById("acc-add-btn").onclick = () => openAccountFormModal(null);

  await loadAccounts();
}

// --- HỒ SƠ CÁ NHÂN & ĐỔI MẬT KHẨU (UC003) ---
export async function renderProfileView(container, { user, refreshUser }) {
  container.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Thông tin hồ sơ cá nhân</h3>
            <p class="card-subtitle">Tên đăng nhập: <strong class="mono">${escapeHtml(user.username)}</strong> • Vai trò: <strong>${escapeHtml(ROLE_LABELS[user.role] || user.role)}</strong></p>
          </div>
        </div>
        <form id="prof-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Họ và tên hiển thị <span class="req">*</span></label>
            <input name="full_name" type="text" value="${escapeHtml(user.full_name)}" required />
            <span class="field-error" data-error-for="full_name"></span>
          </div>
          <div class="form-grid-2">
            <div class="form-group">
              <label>Email</label>
              <input name="email" type="email" value="${escapeHtml(user.email || "")}" />
              <span class="field-error" data-error-for="email"></span>
            </div>
            <div class="form-group">
              <label>Số điện thoại</label>
              <input name="phone" type="tel" value="${escapeHtml(user.phone || "")}" />
              <span class="field-error" data-error-for="phone"></span>
            </div>
          </div>
          ${
            user.household_code
              ? `<div class="banner banner-info">Hộ gia đình liên kết: <strong>${escapeHtml(user.household_code)}</strong> (Căn ${escapeHtml(user.apartment_number)}). Để điều chỉnh nhân khẩu hộ, vui lòng gửi yêu cầu ở mục Phản ánh &amp; Yêu cầu.</div>`
              : ""
          }
          <button type="submit" class="btn btn-primary">Lưu thông tin cá nhân</button>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Đổi mật khẩu tài khoản</h3>
            <p class="card-subtitle">Chính sách bảo mật: ≥ 8 ký tự, gồm chữ hoa, chữ thường, số và ký tự đặc biệt</p>
          </div>
        </div>
        <form id="pw-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Mật khẩu hiện tại <span class="req">*</span></label>
            <input name="current_password" type="password" required />
            <span class="field-error" data-error-for="current_password"></span>
          </div>
          <div class="form-group">
            <label>Mật khẩu mới <span class="req">*</span></label>
            <input name="new_password" type="password" required />
            <span class="field-error" data-error-for="new_password"></span>
          </div>
          <div class="form-group">
            <label>Xác nhận mật khẩu mới <span class="req">*</span></label>
            <input name="confirm_password" type="password" required />
            <span class="field-error" data-error-for="confirm_password"></span>
          </div>
          <button type="submit" class="btn btn-warning">Cập nhật mật khẩu</button>
        </form>
      </div>
    </div>
  `;

  const profForm = document.getElementById("prof-form");
  profForm.onsubmit = async (e) => {
    e.preventDefault();
    clearFormErrors(profForm);
    try {
      const res = await apiRequest("/api/auth/profile", {
        method: "PUT",
        body: { full_name: profForm.full_name.value, email: profForm.email.value, phone: profForm.phone.value },
      });
      await refreshUser();
      showToast(res.message, "success");
    } catch (err) {
      showFormError(profForm, err.message, err.field);
    }
  };

  const pwForm = document.getElementById("pw-form");
  pwForm.onsubmit = async (e) => {
    e.preventDefault();
    clearFormErrors(pwForm);
    try {
      const res = await apiRequest("/api/auth/change-password", {
        method: "POST",
        body: {
          current_password: pwForm.current_password.value,
          new_password: pwForm.new_password.value,
          confirm_password: pwForm.confirm_password.value,
        },
      });
      pwForm.reset();
      showToast(res.message, "success");
    } catch (err) {
      showFormError(pwForm, err.message, err.field);
    }
  };
}
