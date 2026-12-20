/**
 * Tiện ích định dạng tiếng Việt, badge trạng thái, modal, toast và validate form (FR-C02, FR-C08).
 */

export const ROLE_LABELS = {
  ADMIN_BQT: "Ban Quản trị",
  THU_QUY: "Thủ quỹ / Kế toán",
  CU_DAN: "Cư dân / Chủ hộ",
};

const STATUS_MAP = {
  ACTIVE: ["Hoạt động", "badge-success"],
  PENDING: ["Chờ duyệt", "badge-warning"],
  LOCKED: ["Đã khóa", "badge-danger"],
  DISABLED: ["Vô hiệu hóa", "badge-neutral"],
  REJECTED: ["Từ chối", "badge-danger"],
  OCCUPIED: ["Đang ở", "badge-success"],
  VACANT: ["Còn trống", "badge-info"],
  INACTIVE: ["Ngừng hiệu lực", "badge-neutral"],
  MOVED_OUT: ["Đã chuyển đi", "badge-neutral"],
  THUONG_TRU: ["Thường trú", "badge-success"],
  TAM_TRU: ["Tạm trú", "badge-info"],
  TAM_VANG: ["Tạm vắng", "badge-warning"],
  CHUYEN_DI: ["Chuyển đi", "badge-neutral"],
  CHUYEN_DEN: ["Chuyển đến", "badge-success"],
  PAID: ["Đã đóng đủ", "badge-success"],
  PARTIAL: ["Đóng một phần", "badge-warning"],
  UNPAID: ["Chưa đóng", "badge-danger"],
  CLOSED: ["Đã chốt", "badge-neutral"],
  CONFIRMED: ["Đã xác nhận", "badge-success"],
  PENDING_RECONCILIATION: ["Chờ đối soát", "badge-warning"],
  NEED_INFO: ["Cần bổ sung", "badge-info"],
  APPROVED: ["Đã duyệt", "badge-success"],
  DRAFT: ["Bản nháp", "badge-neutral"],
  PUBLISHED: ["Đã phát hành", "badge-success"],
  REVOKED: ["Đã thu hồi", "badge-danger"],
  VERIFIED: ["Toàn vẹn", "badge-success"],
  CORRUPTED: ["Bị hỏng", "badge-danger"],
  SUCCESS: ["Thành công", "badge-success"],
  FAILED: ["Thất bại", "badge-danger"],
  BAT_BUOC_DIEN_TICH: ["Bắt buộc theo m²", "badge-info"],
  TU_NGUYEN: ["Quyên góp tự nguyện", "badge-success"],
  CASH: ["Tiền mặt", "badge-neutral"],
  BANK_TRANSFER: ["Chuyển khoản", "badge-info"],
  EXTENDED: ["Đã gia hạn", "badge-info"],
  ENDED_EARLY: ["Kết thúc sớm", "badge-neutral"],
  EXPIRING_SOON: ["Sắp hết hạn", "badge-warning"],
  EXPIRED: ["Đã hết hạn", "badge-danger"],
};

const TICKET_TYPE_LABELS = {
  SAI_PHI: "Phản ánh sai phí",
  NHAN_KHAU: "Thêm/sửa nhân khẩu",
  HO_CAN_HO: "Cập nhật hộ / căn hộ",
  TAM_TRU_TAM_VANG: "Đăng ký tạm trú / tạm vắng",
  KHAC: "Yêu cầu khác",
};

const NOTI_TYPE_LABELS = {
  THONG_BAO: "Thông báo chung",
  NOI_QUY: "Nội quy chung cư",
  PHAT_HANH_PHI: "Phát hành kỳ phí",
  XAC_NHAN_THANH_TOAN: "Xác nhận thanh toán",
  NHAC_NO: "Nhắc nợ công nợ",
  KET_QUA_TICKET: "Kết quả yêu cầu",
  CANH_BAO: "Cảnh báo hệ thống",
};

export function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function formatVnd(val) {
  const num = Number(val || 0);
  if (!Number.isFinite(num)) return "0";
  return Math.round(num).toLocaleString("vi-VN");
}

export function formatArea(val) {
  const num = Number(val || 0);
  if (!Number.isFinite(num)) return "0";
  return num.toLocaleString("vi-VN", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
}

export function formatDate(val) {
  if (!val) return "—";
  const s = String(val).slice(0, 10);
  const parts = s.split("-");
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return escapeHtml(val);
}

export function formatBillingMonth(val) {
  if (!val) return "—";
  const s = String(val).trim();
  if (s.length >= 7 && s[4] === "-") {
    return `${s.slice(5, 7)}/${s.slice(0, 4)}`;
  }
  return escapeHtml(s);
}

export function formatDateTime(val) {
  if (!val) return "—";
  const s = String(val).trim();
  const [dPart, tPart] = s.split(/[T ]/);
  if (!dPart) return escapeHtml(s);
  const dateFormatted = formatDate(dPart);
  if (tPart) {
    return `${dateFormatted} ${tPart.slice(0, 5)}`;
  }
  return dateFormatted;
}

export function renderBadge(code, customLabel = null) {
  const key = String(code || "").toUpperCase();
  const [label, cls] = STATUS_MAP[key] || [code || "—", "badge-neutral"];
  return `<span class="badge ${cls}">${escapeHtml(customLabel || label)}</span>`;
}

export function ticketTypeLabel(code) {
  return TICKET_TYPE_LABELS[code] || code || "—";
}

export function notiTypeLabel(code) {
  return NOTI_TYPE_LABELS[code] || code || "—";
}

export function debounce(fn, wait = 260) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}

export function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4200);
}

export function clearFormErrors(form) {
  if (!form) return;
  form.querySelectorAll(".input-error").forEach((el) => el.classList.remove("input-error"));
  form.querySelectorAll(".field-error").forEach((el) => (el.textContent = ""));
  const alertBox = form.querySelector(".form-alert");
  if (alertBox) {
    alertBox.hidden = true;
    alertBox.textContent = "";
    alertBox.classList.remove("success");
  }
}

export function showFormError(form, message, field = null) {
  if (!form) return;
  clearFormErrors(form);
  if (field) {
    const input = form.querySelector(`[name="${field}"]`);
    if (input) {
      input.classList.add("input-error");
      input.focus();
    }
    const errEl = form.querySelector(`[data-error-for="${field}"]`);
    if (errEl) {
      errEl.textContent = message;
    }
  }
  const alertBox = form.querySelector(".form-alert");
  if (alertBox) {
    alertBox.textContent = message;
    alertBox.hidden = false;
  } else {
    showToast(message, "error");
  }
}

export function openModal({ title, bodyHtml, footerHtml = "" }) {
  const dialog = document.getElementById("app-modal");
  document.getElementById("app-modal-title").textContent = title;
  document.getElementById("app-modal-body").innerHTML = bodyHtml;
  document.getElementById("app-modal-footer").innerHTML = footerHtml;
  if (!dialog.open) dialog.showModal();
  return dialog;
}

export function closeModal() {
  const dialog = document.getElementById("app-modal");
  if (dialog && dialog.open) dialog.close();
}

export function openConfirm({ title = "Xác nhận thao tác", message, confirmText = "Xác nhận", danger = false }) {
  return new Promise((resolve) => {
    const dialog = document.getElementById("confirm-modal");
    document.getElementById("confirm-modal-title").textContent = title;
    document.getElementById("confirm-modal-body").innerHTML = `<p style="margin:0;">${message}</p>`;
    const okBtn = document.getElementById("confirm-ok-btn");
    const cancelBtn = document.getElementById("confirm-cancel-btn");
    const closeBtn = document.getElementById("confirm-modal-close");

    okBtn.textContent = confirmText;
    okBtn.className = danger ? "btn btn-danger" : "btn btn-primary";

    const cleanup = (val) => {
      okBtn.onclick = null;
      cancelBtn.onclick = null;
      closeBtn.onclick = null;
      if (dialog.open) dialog.close();
      resolve(val);
    };
    okBtn.onclick = () => cleanup(true);
    cancelBtn.onclick = () => cleanup(false);
    closeBtn.onclick = () => cleanup(false);
    dialog.oncancel = (e) => {
      e.preventDefault();
      cleanup(false);
    };
    dialog.showModal();
  });
}

export function renderPagination(container, { page, pageSize, total, onPageChange }) {
  if (!container) return;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);

  container.innerHTML = `
    <div>Hiển thị <strong>${start}–${end}</strong> trên tổng số <strong>${total}</strong> bản ghi</div>
    <div class="pagination-controls">
      <button type="button" class="btn btn-outline btn-sm" data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>‹ Trước</button>
      <span>Trang <strong>${page}</strong> / ${totalPages}</span>
      <button type="button" class="btn btn-outline btn-sm" data-page="${page + 1}" ${page >= totalPages ? "disabled" : ""}>Sau ›</button>
    </div>
  `;
  container.querySelectorAll("button[data-page]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = Number(btn.dataset.page);
      if (target >= 1 && target <= totalPages) onPageChange(target);
    });
  });
}

export function printHtml(htmlContent) {
  const area = document.getElementById("print-area");
  area.innerHTML = htmlContent;
  window.print();
}

export function renderReceiptModal(payment) {
  const isConfirmed = String(payment?.status || "").toUpperCase() === "CONFIRMED";
  const html = `
    ${
      !isConfirmed
        ? `<div class="banner banner-warning" data-receipt-unconfirmed="true" style="margin-bottom:12px;">
            Giao dịch đang ở trạng thái <strong>${escapeHtml(payment?.status || "CHƯA XÁC NHẬN")}</strong> — chưa đủ điều kiện cấp/in biên lai chính thức.
          </div>`
        : ""
    }
    <div class="receipt-box" id="printable-receipt" data-receipt-confirmed="${isConfirmed ? "true" : "false"}">
      <div class="receipt-head">
        <div class="muted" style="font-size:12px;">BAN QUẢN TRỊ CHUNG CƯ BLUEMOON • NGÃ TƯ VĂN PHÚ</div>
        <h4>${isConfirmed ? "Biên lai xác nhận thu tiền" : "Thông tin giao dịch (Chưa cấp biên lai)"}</h4>
        <div class="mono fw-700">${escapeHtml(payment.receipt_code)}</div>
      </div>
      <div class="receipt-rows">
        <div class="receipt-row"><span>Hộ gia đình / Căn hộ:</span><strong>${escapeHtml(payment.household_code)} (Căn ${escapeHtml(payment.apartment_number)})</strong></div>
        <div class="receipt-row"><span>Chủ hộ:</span><span>${escapeHtml(payment.head_name || "—")}</span></div>
        <div class="receipt-row"><span>Khoản thu / Quỹ:</span><strong>${escapeHtml(payment.fee_name)}</strong></div>
        ${payment.billing_month ? `<div class="receipt-row"><span>Kỳ thu:</span><span>${formatBillingMonth(payment.billing_month)}</span></div>` : ""}
        <div class="receipt-row"><span>Hình thức thanh toán:</span><span>${renderBadge(payment.method)}</span></div>
        ${payment.reference_code ? `<div class="receipt-row"><span>Mã tham chiếu CK:</span><span class="mono">${escapeHtml(payment.reference_code)}</span></div>` : ""}
        <div class="receipt-row"><span>Số tiền thực nộp:</span><strong class="text-success" style="font-size:16px;">${formatVnd(payment.amount)} đ</strong></div>
        <div class="receipt-row"><span>Thời điểm ghi nhận:</span><span>${formatDateTime(payment.paid_at)}</span></div>
        <div class="receipt-row"><span>Người thu / Đối soát:</span><span>${escapeHtml(payment.collector_name || "Chờ đối soát")}</span></div>
        <div class="receipt-row"><span>Trạng thái:</span><span>${renderBadge(payment.status)}</span></div>
      </div>
    </div>
  `;
  openModal({
    title: isConfirmed ? `Biên lai ${payment.receipt_code}` : `Giao dịch ${payment.receipt_code}`,
    bodyHtml: html,
    footerHtml: `
      ${isConfirmed ? `<button type="button" class="btn btn-outline" id="receipt-print-btn">In biên lai</button>` : ""}
      <button type="button" class="btn btn-primary" id="receipt-close-btn">Đóng</button>
    `,
  });
  document.getElementById("receipt-close-btn").onclick = closeModal;
  const printBtn = document.getElementById("receipt-print-btn");
  if (printBtn) {
    printBtn.onclick = () => {
      const content = document.getElementById("printable-receipt").outerHTML;
      printHtml(content);
    };
  }
}
