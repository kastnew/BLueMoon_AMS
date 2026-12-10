/**
 * Màn hình Thống kê Tài chính & Báo cáo Hành chính cho Chính quyền (UC016)
 */

import { apiRequest, buildQuery, downloadFile } from "../api.js";
import { renderDonutChart, renderHorizontalBars } from "../charts.js";
import { escapeHtml, formatBillingMonth, formatDate, formatDateTime, formatVnd, printHtml, renderBadge } from "../utils.js";

export async function renderReportsView(container, { user }) {
  const isAdmin = user.role === "ADMIN_BQT";
  let currentTab = "financial";

  container.innerHTML = `
    <div class="tabs-bar" role="tablist">
      <button type="button" class="tab-btn active" data-rtab="financial">Thống kê Tài chính</button>
      ${isAdmin ? `<button type="button" class="tab-btn" data-rtab="admin">Báo cáo Hành chính (Chính quyền)</button>` : ""}
    </div>
    <div id="rep-tab-body"></div>
  `;

  const bodyEl = document.getElementById("rep-tab-body");
  const tabs = container.querySelectorAll("[data-rtab]");
  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      currentTab = btn.dataset.rtab;
      tabs.forEach((b) => b.classList.toggle("active", b === btn));
      renderTab();
    });
  });

  async function renderTab() {
    if (currentTab === "financial") await renderFinancialTab();
    else await renderAdminReportTab();
  }

  async function renderFinancialTab() {
    bodyEl.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group">
              <label>Từ kỳ (Tháng)</label>
              <input type="month" id="fin-from-month" value="2026-11" />
            </div>
            <div class="form-group">
              <label>Đến kỳ (Tháng)</label>
              <input type="month" id="fin-to-month" value="2026-11" />
            </div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-outline" id="fin-5y-btn">Tổng hợp 5 năm</button>
            <button type="button" class="btn btn-primary" id="fin-run-btn">Xem thống kê</button>
            <button type="button" class="btn btn-outline" id="fin-csv-btn">Xuất CSV đầy đủ</button>
            <button type="button" class="btn btn-outline" id="fin-print-btn">In / Xuất PDF</button>
          </div>
        </div>
        <div id="fin-report-content"></div>
      </div>
    `;

    function getFinParams() {
      const fm = document.getElementById("fin-from-month").value || "2026-11";
      const tm = document.getElementById("fin-to-month").value || fm;
      return fm === tm ? { billing_month: fm } : { from_month: fm, to_month: tm };
    }

    async function loadFin() {
      const rep = await apiRequest(`/api/reports/financial${buildQuery(getFinParams())}`);
      const periodText = rep.period_label || formatBillingMonth(rep.billing_month);
      const contentEl = document.getElementById("fin-report-content");
      contentEl.innerHTML = `
        <div id="fin-printable">
          <div class="kpi-grid" style="margin-bottom:16px;">
            <div class="kpi-card"><div class="kpi-label">Tổng phải thu bắt buộc (${escapeHtml(periodText)})</div><div class="kpi-value">${formatVnd(rep.mandatory_receivable)} đ</div></div>
            <div class="kpi-card"><div class="kpi-label">Đã thu bắt buộc</div><div class="kpi-value text-success">${formatVnd(rep.mandatory_collected)} đ</div></div>
            <div class="kpi-card"><div class="kpi-label">Còn nợ bắt buộc</div><div class="kpi-value text-danger">${formatVnd(rep.mandatory_remaining)} đ</div></div>
            <div class="kpi-card"><div class="kpi-label">Tổng thu Quỹ tự nguyện</div><div class="kpi-value" style="color:var(--primary);">${formatVnd(rep.voluntary_total)} đ</div></div>
          </div>

          <div class="grid-2" style="margin-bottom:16px;">
            <div class="card">
              <h4 style="margin:0 0 10px;">Cơ cấu thu (${escapeHtml(periodText)})</h4>
              <div id="fin-donut"></div>
            </div>
            <div class="card">
              <h4 style="margin:0 0 10px;">Tổng hợp Quỹ đóng góp tự nguyện</h4>
              <div id="fin-vol-bars"></div>
            </div>
          </div>

          <h4 style="margin:0 0 8px;">Tổng hợp theo từng khoản thu bắt buộc</h4>
          <div class="table-wrap" style="margin-bottom:16px;">
            <table>
              <thead><tr><th>Khoản thu</th><th class="num">Phải thu (đ)</th><th class="num">Đã thu (đ)</th><th class="num">Còn nợ (đ)</th><th class="num">Số hộ đủ</th><th class="num">Số hộ nợ</th></tr></thead>
              <tbody>
                ${
                  rep.category_summary.length
                    ? rep.category_summary
                        .map(
                          (c) => `<tr>
                            <td class="fw-600">${escapeHtml(c.fee_name)}</td>
                            <td class="num">${formatVnd(c.receivable)}</td>
                            <td class="num text-success">${formatVnd(c.collected)}</td>
                            <td class="num text-danger">${formatVnd(c.remaining)}</td>
                            <td class="num">${c.paid_count}</td>
                            <td class="num">${c.unpaid_count}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="6" class="empty-state">Chưa phát hành hóa đơn cho kỳ này.</td></tr>`
                }
              </tbody>
            </table>
          </div>

          <div class="banner banner-warning" style="margin-bottom:12px;">
            <strong>Ghi chú báo cáo quỹ (UC016):</strong> ${escapeHtml(rep.expense_note)}
          </div>

          <h4 style="margin:0 0 8px;">Danh sách hộ còn dư nợ trong kỳ (${rep.debtors.length})</h4>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Mã hộ</th><th>Căn hộ</th><th>Chủ hộ</th><th>Khoản thu</th><th class="num">Phải thu (đ)</th><th class="num">Đã nộp (đ)</th><th class="num">Còn nợ (đ)</th><th>Hạn nộp</th></tr></thead>
              <tbody>
                ${
                  rep.debtors.length
                    ? rep.debtors
                        .map(
                          (d) => `<tr>
                            <td class="mono fw-600">${escapeHtml(d.household_code)}</td>
                            <td>Căn ${escapeHtml(d.apartment_number)}</td>
                            <td>${escapeHtml(d.head_name)}</td>
                            <td>${escapeHtml(d.fee_name)}</td>
                            <td class="num">${formatVnd(d.amount)}</td>
                            <td class="num text-success">${formatVnd(d.paid_amount)}</td>
                            <td class="num text-danger fw-700">${formatVnd(d.remaining_amount)}</td>
                            <td>${formatDate(d.due_date)}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="8" class="empty-state text-success">100% các hộ đã hoàn thành nghĩa vụ nộp phí kỳ này.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      `;

      renderDonutChart(document.getElementById("fin-donut"), {
        centerLabel: "Phải thu",
        centerValue: `${formatVnd(rep.mandatory_receivable)} đ`,
        segments: [
          { label: "Đã thu", value: Number(rep.mandatory_collected), color: "#059669" },
          { label: "Còn nợ", value: Number(rep.mandatory_remaining), color: "#dc2626" },
        ],
        formatValue: (v) => `${formatVnd(v)} đ`,
      });
      renderHorizontalBars(document.getElementById("fin-vol-bars"), {
        items: rep.voluntary_summary.map((v) => ({
          label: `${v.fund_name} (${v.donor_count} lượt)`,
          value: Number(v.collected),
          color: "#0284c7",
        })),
        formatValue: (v) => `${formatVnd(v)} đ`,
      });
    }

    document.getElementById("fin-5y-btn").onclick = () => {
      const now = new Date();
      const endY = now.getFullYear();
      const endM = String(now.getMonth() + 1).padStart(2, "0");
      document.getElementById("fin-from-month").value = `${endY - 5}-${endM}`;
      document.getElementById("fin-to-month").value = `${endY}-${endM}`;
      loadFin();
    };
    document.getElementById("fin-run-btn").onclick = loadFin;
    document.getElementById("fin-csv-btn").onclick = () => {
      downloadFile(`/api/reports/export${buildQuery({ kind: "FINANCIAL", ...getFinParams() })}`);
    };
    document.getElementById("fin-print-btn").onclick = () => {
      const html = document.getElementById("fin-printable").innerHTML;
      printHtml(`<h2>BÁO CÁO TÀI CHÍNH CHUNG CƯ BLUEMOON</h2>${html}`);
    };
    await loadFin();
  }

  async function renderAdminReportTab() {
    const todayIso = new Date().toISOString().slice(0, 10);
    const fundsRes = await apiRequest("/api/fee-categories?type=TU_NGUYEN");

    bodyEl.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Trích xuất Báo cáo Hành chính cho Chính quyền / Tổ dân phố</h3>
            <p class="card-subtitle">Tuân thủ giới hạn dữ liệu cá nhân theo Nghị định 13/2023/NĐ-CP</p>
          </div>
        </div>
        <div class="toolbar">
          <div class="toolbar-filters">
            <div class="form-group" style="min-width:250px;">
              <label>Loại báo cáo hành chính</label>
              <select id="adm-rep-type">
                <option value="CU_TRI">Danh sách Cử tri đủ tuổi bầu cử (≥ 18 tuổi)</option>
                <option value="SU_KIEN_TIEM_PHONG">Danh sách Dân cư sự kiện / Tiêm phòng (theo độ tuổi)</option>
                <option value="TAM_TRU_TAM_VANG">Báo cáo Tạm trú / Tạm vắng</option>
                <option value="QUY_TU_THIEN">Báo cáo Quỹ từ thiện công khai (ẩn CCCD/SĐT)</option>
              </select>
            </div>
            <div class="form-group" id="adm-ref-group">
              <label>Ngày tham chiếu (bầu cử / sự kiện)</label>
              <input type="date" id="adm-ref-date" value="${todayIso}" />
            </div>
            <div class="form-group" id="adm-age-group" hidden>
              <label>Khoảng tuổi (Từ – Đến)</label>
              <div style="display:flex;gap:6px;">
                <input type="number" id="adm-min-age" value="0" min="0" max="120" style="width:78px;" />
                <input type="number" id="adm-max-age" value="15" min="0" max="120" style="width:78px;" />
              </div>
            </div>
            <div class="form-group" id="adm-range-group" hidden>
              <label>Khoảng thời gian tạm trú/vắng</label>
              <div style="display:flex;gap:6px;">
                <input type="date" id="adm-from-date" value="2026-01-01" />
                <input type="date" id="adm-to-date" value="2027-12-31" />
              </div>
            </div>
            <div class="form-group" id="adm-fund-group" hidden>
              <label>Đợt vận động quỹ</label>
              <select id="adm-fund-id">
                <option value="">Tất cả các quỹ</option>
                ${fundsRes.items.map((f) => `<option value="${f.id}">${escapeHtml(f.name)}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="toolbar-actions">
            <button type="button" class="btn btn-primary" id="adm-run-btn">Trích xuất xem trước</button>
            <button type="button" class="btn btn-outline" id="adm-csv-btn">Xuất file CSV</button>
            <button type="button" class="btn btn-outline" id="adm-print-btn">In báo cáo</button>
          </div>
        </div>
        <div id="adm-report-content"></div>
      </div>
    `;

    const typeSel = document.getElementById("adm-rep-type");
    function syncFilters() {
      const t = typeSel.value;
      document.getElementById("adm-ref-group").hidden = !(t === "CU_TRI" || t === "SU_KIEN_TIEM_PHONG");
      document.getElementById("adm-age-group").hidden = t !== "SU_KIEN_TIEM_PHONG";
      document.getElementById("adm-range-group").hidden = t !== "TAM_TRU_TAM_VANG";
      document.getElementById("adm-fund-group").hidden = t !== "QUY_TU_THIEN";
    }
    typeSel.onchange = syncFilters;
    syncFilters();

    function currentParams() {
      return {
        report_type: typeSel.value,
        reference_date: document.getElementById("adm-ref-date").value,
        min_age: document.getElementById("adm-min-age").value,
        max_age: document.getElementById("adm-max-age").value,
        from_date: document.getElementById("adm-from-date").value,
        to_date: document.getElementById("adm-to-date").value,
        fee_category_id: document.getElementById("adm-fund-id").value,
      };
    }

    async function loadAdminRep() {
      const p = currentParams();
      const contentEl = document.getElementById("adm-report-content");
      try {
        const res = await apiRequest(`/api/reports/admin${buildQuery(p)}`);
        if (res.report_type === "QUY_TU_THIEN") {
          contentEl.innerHTML = `
            <div class="banner banner-info" style="margin-bottom:10px;">
              Tìm thấy <strong>${res.count}</strong> khoản đóng góp • ${escapeHtml(res.privacy_note)}
            </div>
            <div class="table-wrap" id="adm-printable">
              <table>
                <thead><tr><th>Mã BL</th><th>Quỹ vận động</th><th>Hộ / Căn hộ</th><th>Đại diện</th><th>CCCD (ẩn)</th><th>SĐT (ẩn)</th><th class="num">Số tiền (đ)</th><th>Thời điểm</th></tr></thead>
                <tbody>
                  ${
                    res.items.length
                      ? res.items
                          .map(
                            (it) => `<tr>
                              <td class="mono">${escapeHtml(it.receipt_code)}</td>
                              <td>${escapeHtml(it.fund_name)}</td>
                              <td>${escapeHtml(it.household_code)} (Căn ${escapeHtml(it.apartment_number)})</td>
                              <td>${escapeHtml(it.head_name)}</td>
                              <td class="mono">${escapeHtml(it.masked_id || "—")}</td>
                              <td class="mono">${escapeHtml(it.masked_phone || "—")}</td>
                              <td class="num fw-700">${formatVnd(it.amount)}</td>
                              <td>${formatDateTime(it.paid_at)}</td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="8" class="empty-state">Không có dữ liệu phù hợp.</td></tr>`
                  }
                </tbody>
              </table>
            </div>
          `;
        } else {
          contentEl.innerHTML = `
            <div class="banner banner-info" style="margin-bottom:10px;">
              Tổng số bản ghi phù hợp: <strong>${res.count}</strong> • Ngày tham chiếu: <strong>${formatDate(res.reference_date)}</strong>
            </div>
            <div class="table-wrap" id="adm-printable">
              <table>
                <thead><tr><th>Họ và tên</th><th>Căn hộ / Mã hộ</th><th>Ngày sinh</th><th>Giới tính</th><th>Trạng thái</th><th>Ghi chú đối chiếu</th></tr></thead>
                <tbody>
                  ${
                    res.items.length
                      ? res.items
                          .map(
                            (it) => `<tr>
                              <td class="fw-600">${escapeHtml(it.full_name)}</td>
                              <td>Căn ${escapeHtml(it.apartment_number)} (${escapeHtml(it.household_code)})</td>
                              <td>${formatDate(it.date_of_birth)}</td>
                              <td>${escapeHtml(it.gender || "—")}</td>
                              <td>${renderBadge(it.status)}</td>
                              <td>${escapeHtml(it.note)}</td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="6" class="empty-state">Không có dữ liệu phù hợp tiêu chí lọc.</td></tr>`
                  }
                </tbody>
              </table>
            </div>
          `;
        }
      } catch (err) {
        contentEl.innerHTML = `<div class="banner banner-danger">${escapeHtml(err.message)}</div>`;
      }
    }

    document.getElementById("adm-run-btn").onclick = loadAdminRep;
    document.getElementById("adm-csv-btn").onclick = () => {
      downloadFile(`/api/reports/export${buildQuery({ kind: "ADMIN", ...currentParams() })}`);
    };
    document.getElementById("adm-print-btn").onclick = () => {
      const box = document.getElementById("adm-printable");
      if (!box) return;
      printHtml(`<h2>BÁO CÁO HÀNH CHÍNH CHUNG CƯ BLUEMOON</h2>${box.innerHTML}`);
    };
    await loadAdminRep();
  }

  await renderTab();
}
