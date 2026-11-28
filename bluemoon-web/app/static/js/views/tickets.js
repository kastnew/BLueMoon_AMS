/**
 * Màn hình Quản lý Yêu cầu / Phản ánh Ticket theo cơ chế Maker-Checker (UC008 - UC009)
 */

import { apiRequest, buildQuery } from "../api.js";
import {
  clearFormErrors,
  closeModal,
  debounce,
  escapeHtml,
  formatDate,
  formatDateTime,
  openModal,
  renderBadge,
  renderPagination,
  showFormError,
  showToast,
  ticketTypeLabel,
} from "../utils.js";

export async function renderTicketsView(container, { user }) {
  const isAdmin = user.role === "ADMIN_BQT";
  const isResident = user.role === "CU_DAN";
  const state = { keyword: "", status: "", type: "", page: 1 };

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-filters">
          <div class="form-group" style="min-width:220px;">
            <label>Tìm kiếm tiêu đề / nội dung / hộ</label>
            <input type="text" id="tk-search" placeholder="Nhập từ khóa..." />
          </div>
          <div class="form-group">
            <label>Loại yêu cầu</label>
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
            <label>Trạng thái</label>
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

  async function loadTickets() {
    const res = await apiRequest(`/api/tickets${buildQuery({ ...state, page_size: 12 })}`);
    const tbody = document.getElementById("tk-tbody");
    tbody.innerHTML = res.items.length
      ? res.items
          .map(
            (t) => `
        <tr>
          <td class="mono fw-700">#${t.id}</td>
          <td><span class="badge badge-info">${escapeHtml(ticketTypeLabel(t.type))}</span></td>
          <td>
            <div class="fw-600">${escapeHtml(t.title)}</div>
            <div class="muted" style="font-size:12px;">Hộ ${escapeHtml(t.household_code)} (Căn ${escapeHtml(t.apartment_number)}) • ${escapeHtml(t.author_name || "")}</div>
          </td>
          <td>${formatDateTime(t.created_at)}</td>
          <td>${renderBadge(t.status)}</td>
          <td>${escapeHtml(t.handler_name || "Chưa phân công")}</td>
          <td style="text-align:right;">
            <button type="button" class="btn btn-outline btn-sm" data-tk-view="${t.id}">
              ${isAdmin && (t.status === "PENDING" || t.status === "NEED_INFO") ? "Xem &amp; Duyệt" : "Chi tiết"}
            </button>
          </td>
        </tr>`
          )
          .join("")
      : `<tr><td colspan="7" class="empty-state">Không có yêu cầu / phản ánh nào phù hợp.</td></tr>`;

    tbody.querySelectorAll("[data-tk-view]").forEach((btn) => {
      btn.onclick = () => openTicketDetailModal(Number(btn.dataset.tkView));
    });

    renderPagination(document.getElementById("tk-pagination"), {
      page: res.page,
      pageSize: res.page_size,
      total: res.total,
      onPageChange: (p) => {
        state.page = p;
        loadTickets();
      },
    });
  }

  async function openTicketDetailModal(ticketId) {
    const res = await apiRequest(`/api/tickets/${ticketId}`);
    const t = res.ticket;
    const canProcess = isAdmin && (t.status === "PENDING" || t.status === "NEED_INFO");
    const p = t.proposed_json;

    let proposedHtml = "";
    if (p && p.action === "ADD_RESIDENT") {
      proposedHtml = `
        <div class="banner banner-info" style="margin:12px 0;">
          <strong>Dữ liệu nhân khẩu đề xuất bổ sung (chưa ghi vào CSDL chính thức):</strong>
          <div style="margin-top:6px;">
            Họ tên: <strong>${escapeHtml(p.full_name)}</strong> • Ngày sinh: <strong>${formatDate(p.date_of_birth)}</strong> •
            Giới tính: ${escapeHtml(p.gender)} • CCCD: <span class="mono">${escapeHtml(p.id_number || "—")}</span> •
            Quan hệ: <strong>${escapeHtml(p.relationship)}</strong>
          </div>
        </div>
      `;
    } else if (p && p.action === "REGISTER_RESIDENCE") {
      proposedHtml = `
        <div class="banner banner-info" style="margin:12px 0;">
          <strong>Đề xuất đăng ký Tạm trú / Tạm vắng:</strong>
          <div style="margin-top:6px;">
            Loại: ${renderBadge(p.type)} • Từ <strong>${formatDate(p.from_date)}</strong> đến <strong>${formatDate(p.to_date)}</strong> • Lý do: ${escapeHtml(p.reason || "—")}
          </div>
        </div>
      `;
    }

    openModal({
      title: `Yêu cầu #${t.id} — ${ticketTypeLabel(t.type)}`,
      bodyHtml: `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
          <div><strong>${escapeHtml(t.title)}</strong></div>
          <div>${renderBadge(t.status)}</div>
        </div>
        <div class="muted" style="font-size:12.5px;margin-bottom:10px;">
          Hộ <strong>${escapeHtml(t.household_code)}</strong> (Căn ${escapeHtml(t.apartment_number)}) • Người gửi: ${escapeHtml(t.author_name)} • Lúc: ${formatDateTime(t.created_at)}
        </div>
        <div style="padding:12px;background:var(--surface-alt);border:1px solid var(--border);border-radius:8px;white-space:pre-wrap;">${escapeHtml(t.content)}</div>
        ${proposedHtml}
        ${
          t.response
            ? `<div class="banner ${t.status === "REJECTED" ? "banner-danger" : "banner-success"}" style="margin-top:12px;">
                <strong>Phản hồi của BQT (${escapeHtml(t.handler_name || "BQT")} • ${formatDateTime(t.responded_at)}):</strong>
                <div style="margin-top:4px;">${escapeHtml(t.response)}</div>
              </div>`
            : ""
        }
        ${
          canProcess
            ? `<form id="tk-process-form" class="form-stack" style="margin-top:16px;border-top:1px solid var(--border);padding-top:14px;" novalidate>
                <div class="form-alert" hidden></div>
                <div class="form-grid-2">
                  <div class="form-group">
                    <label>Quyết định xử lý <span class="req">*</span></label>
                    <select name="decision" id="tk-decision">
                      <option value="APPROVED">Phê duyệt (APPROVED)</option>
                      <option value="NEED_INFO">Yêu cầu bổ sung (NEED_INFO)</option>
                      <option value="REJECTED">Từ chối (REJECTED)</option>
                    </select>
                  </div>
                  ${
                    p
                      ? `<div class="form-group" style="justify-content:flex-end;">
                          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
                            <input type="checkbox" name="apply_changes" checked style="width:auto;" />
                            <span>Tự động áp dụng thay đổi vào CSDL khi duyệt</span>
                          </label>
                        </div>`
                      : ""
                  }
                </div>
                <div class="form-group">
                  <label>Nội dung phản hồi / Lý do (bắt buộc khi Từ chối hoặc Cần bổ sung)</label>
                  <textarea name="response" rows="3" placeholder="Nhập phản hồi gửi tới cư dân..."></textarea>
                  <span class="field-error" data-error-for="response"></span>
                </div>
              </form>`
            : ""
        }
      `,
      footerHtml: canProcess
        ? `<button type="button" class="btn btn-outline" id="tk-det-close">Đóng</button>
           <button type="submit" form="tk-process-form" class="btn btn-primary">Xác nhận xử lý</button>`
        : `<button type="button" class="btn btn-primary" id="tk-det-close">Đóng</button>`,
    });

    document.getElementById("tk-det-close").onclick = closeModal;
    const pForm = document.getElementById("tk-process-form");
    if (pForm) {
      pForm.onsubmit = async (e) => {
        e.preventDefault();
        clearFormErrors(pForm);
        try {
          const res = await apiRequest(`/api/tickets/${t.id}/process`, {
            method: "POST",
            body: {
              decision: pForm.decision.value,
              response: pForm.response.value,
              apply_changes: pForm.apply_changes ? pForm.apply_changes.checked : true,
            },
          });
          closeModal();
          showToast(res.message, "success");
          loadTickets();
        } catch (err) {
          showFormError(pForm, err.message, err.field);
        }
      };
    }
  }

  async function openCreateTicketModal() {
    const resList = await apiRequest("/api/residents?page_size=100");
    const members = resList.items;

    openModal({
      title: "Gửi Yêu cầu / Phản ánh tới Ban Quản trị (UC008)",
      bodyHtml: `
        <form id="tk-create-form" class="form-stack" novalidate>
          <div class="form-alert" hidden></div>
          <div class="form-group">
            <label>Loại yêu cầu <span class="req">*</span></label>
            <select name="type" id="tk-create-type">
              <option value="NHAN_KHAU">Đề xuất thêm nhân khẩu mới</option>
              <option value="TAM_TRU_TAM_VANG">Đăng ký tạm trú / tạm vắng</option>
              <option value="SAI_PHI">Phản ánh sai sót phí / công nợ</option>
              <option value="HO_CAN_HO">Cập nhật thông tin hộ / căn hộ</option>
              <option value="KHAC">Yêu cầu / Phản ánh khác</option>
            </select>
          </div>
          <div class="form-group">
            <label>Tiêu đề <span class="req">*</span></label>
            <input name="title" type="text" placeholder="Ví dụ: Đề nghị thêm nhân khẩu mới chuyển đến" required />
            <span class="field-error" data-error-for="title"></span>
          </div>
          <div class="form-group">
            <label>Nội dung chi tiết <span class="req">*</span></label>
            <textarea name="content" rows="3" placeholder="Mô tả chi tiết nội dung yêu cầu..." required></textarea>
            <span class="field-error" data-error-for="content"></span>
          </div>

          <!-- Khối nhập liệu cấu trúc Maker-Checker cho NHAN_KHAU -->
          <div id="tk-prop-resident" class="card" style="padding:12px;background:var(--surface-alt);">
            <div class="fw-600" style="margin-bottom:8px;">Thông tin nhân khẩu đề xuất thêm (BQT sẽ duyệt trước khi lưu)</div>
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
          </div>
        </form>
      `,
      footerHtml: `
        <button type="button" class="btn btn-outline" id="tk-cr-cancel">Hủy</button>
        <button type="submit" form="tk-create-form" class="btn btn-primary">Gửi yêu cầu</button>
      `,
    });

    document.getElementById("tk-cr-cancel").onclick = closeModal;
    const typeSel = document.getElementById("tk-create-type");
    const boxRes = document.getElementById("tk-prop-resident");
    const boxRec = document.getElementById("tk-prop-residence");
    const syncBoxes = () => {
      boxRes.hidden = typeSel.value !== "NHAN_KHAU";
      boxRec.hidden = typeSel.value !== "TAM_TRU_TAM_VANG";
    };
    typeSel.onchange = syncBoxes;
    syncBoxes();

    const form = document.getElementById("tk-create-form");
    form.onsubmit = async (e) => {
      e.preventDefault();
      clearFormErrors(form);
      try {
        const t = form.type.value;
        let proposed_data = null;
        if (t === "NHAN_KHAU") {
          proposed_data = {
            action: "ADD_RESIDENT",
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
            reason: form.content.value,
          };
        }
        const out = await apiRequest("/api/tickets", {
          method: "POST",
          body: { type: t, title: form.title.value, content: form.content.value, proposed_data },
        });
        closeModal();
        showToast(out.message, "success");
        loadTickets();
      } catch (err) {
        showFormError(form, err.message, err.field);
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
