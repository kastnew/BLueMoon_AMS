/**
 * Bộ điều phối chính (Router, Auth Session, RBAC Sidebar) cho BlueMoon AMS v1.0
 */

import { apiRequest, isNetworkError, resetUnauthorizedState, setUnauthorizedHandler } from "./api.js";
import { ROLE_LABELS, clearFormErrors, closeModal, escapeHtml, showFormError, showToast } from "./utils.js";
import { renderDashboardView } from "./views/dashboard.js";
import { renderHouseholdsView } from "./views/households.js";
import { renderBillingView } from "./views/billing.js";
import { renderReportsView } from "./views/reports.js";
import { renderTicketsView } from "./views/tickets.js";
import { renderNotificationsView } from "./views/notifications.js";
import { renderAccountsView, renderProfileView } from "./views/accounts.js";
import { renderSystemView } from "./views/system.js";

const state = {
  user: null,
  currentRoute: "dashboard",
  navigationToken: 0,
  handlingUnauthorized: false,
};

export const MENU_CONFIG = [
  { id: "dashboard", label: "Tổng quan", icon: "◈", roles: ["ADMIN_BQT", "THU_QUY", "CU_DAN"] },
  { id: "households", label: "Hộ khẩu & Nhân khẩu", icon: "⌂", roles: ["ADMIN_BQT", "THU_QUY", "CU_DAN"] },
  { id: "billing", label: "Quản lý Thu phí", icon: "₫", roles: ["ADMIN_BQT", "THU_QUY", "CU_DAN"] },
  { id: "reports", label: "Thống kê & Báo cáo", icon: "▤", roles: ["ADMIN_BQT", "THU_QUY"] },
  { id: "tickets", label: "Phản ánh & Yêu cầu", icon: "✉", roles: ["ADMIN_BQT", "CU_DAN"] },
  { id: "notifications", label: "Thông báo & Nội quy", icon: "⚑", roles: ["ADMIN_BQT", "THU_QUY", "CU_DAN"] },
  { id: "accounts", label: "Tài khoản & Phân quyền", icon: "⚙", roles: ["ADMIN_BQT"] },
  { id: "system", label: "Nhật ký & Sao lưu", icon: "⛨", roles: ["ADMIN_BQT"] },
  { id: "profile", label: "Hồ sơ cá nhân", icon: "☺", roles: ["ADMIN_BQT", "THU_QUY", "CU_DAN"] },
];

export function getAllowedMenuItems(role) {
  return MENU_CONFIG.filter((item) => item.roles.includes(role));
}

export function resolveAuthorizedRoute(role, rawHash) {
  const requested = String(rawHash || "#dashboard").replace(/^#/, "").split("?")[0] || "dashboard";
  const allowed = getAllowedMenuItems(role).map((item) => item.id);
  return allowed.includes(requested) ? requested : "dashboard";
}

const ROUTE_META = {
  dashboard: ["Tổng quan hệ thống", "Theo dõi tình hình thu phí, nhân khẩu và công việc cần xử lý"],
  households: ["Quản lý Căn hộ, Hộ gia đình & Nhân khẩu", "Hồ sơ cư trú, tạm trú/tạm vắng và nhập dữ liệu chuẩn hóa"],
  billing: ["Quản lý Khoản thu, Tính phí & Công nợ", "Phát hành kỳ phí, thu tiền tại quầy, đối soát chuyển khoản & chốt sổ"],
  reports: ["Thống kê & Trích xuất Báo cáo", "Báo cáo tài chính và báo cáo hành chính cung cấp cho Chính quyền"],
  tickets: ["Yêu cầu & Phản ánh (Maker–Checker)", "Tiếp nhận, đối chiếu và phê duyệt cập nhật hồ sơ cư dân"],
  notifications: ["Thông báo Điện tử & Nội quy", "Công bố nội quy, thông báo kỳ thu phí và nhắc nợ"],
  accounts: ["Quản lý Tài khoản & Phân quyền RBAC", "Phê duyệt đăng ký mới, phân quyền và mở khóa tài khoản"],
  system: ["Nhật ký Hệ thống & Sao lưu Dữ liệu", "Truy vết Audit Log, cảnh báo bảo mật và sao lưu/phục hồi CSDL"],
  profile: ["Hồ sơ cá nhân & Bảo mật", "Cập nhật thông tin liên hệ và đổi mật khẩu tài khoản"],
};

function renderSidebar(user) {
  const nav = document.getElementById("sidebar-nav");
  const visibleItems = getAllowedMenuItems(user.role);
  nav.innerHTML = visibleItems
    .map(
      (item) => `
      <a href="#${item.id}" class="nav-link ${state.currentRoute === item.id ? "active" : ""}" data-route="${item.id}">
        <span class="nav-link-main"><i class="nav-icon">${item.icon}</i><span>${escapeHtml(item.label)}</span></span>
      </a>`
    )
    .join("");

  nav.querySelectorAll(".nav-link").forEach((el) => {
    el.addEventListener("click", () => closeMobileSidebar());
  });

  document.getElementById("user-fullname").textContent = user.full_name;
  document.getElementById("user-role-label").textContent = ROLE_LABELS[user.role] || user.role;
  const initials = (user.full_name || "BM")
    .split(/\s+/)
    .slice(-2)
    .map((p) => p[0] || "")
    .join("")
    .toUpperCase();
  document.getElementById("user-avatar").textContent = initials || "BM";
  document.getElementById("topbar-role-badge").textContent =
    (ROLE_LABELS[user.role] || user.role) + (user.household_code ? ` • ${user.household_code}` : "");
}

function closeMobileSidebar() {
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  if (sidebar) sidebar.classList.remove("open");
  if (backdrop) backdrop.hidden = true;
}

function closeAllOverlays() {
  closeModal();
  const confirmDialog = document.getElementById("confirm-modal");
  if (confirmDialog && confirmDialog.open) {
    confirmDialog.close();
  }
  closeMobileSidebar();
}

function clearBootstrapNetworkBanner() {
  const banner = document.getElementById("bootstrap-network-banner");
  if (banner) banner.remove();
}

function renderBootstrapNetworkBanner(message, onRetry) {
  clearBootstrapNetworkBanner();
  const panel = document.querySelector(".auth-form-panel");
  if (!panel) return;
  const banner = document.createElement("div");
  banner.id = "bootstrap-network-banner";
  banner.className = "banner banner-danger";
  banner.setAttribute("role", "alert");
  banner.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
      <div>
        <strong>Mất kết nối tới máy chủ</strong>
        <div>${escapeHtml(message)}</div>
      </div>
      <button type="button" class="btn btn-outline btn-sm" id="bootstrap-retry-btn">Thử lại kết nối</button>
    </div>
  `;
  panel.prepend(banner);
  const retryBtn = banner.querySelector("#bootstrap-retry-btn");
  if (retryBtn) {
    retryBtn.addEventListener("click", async () => {
      retryBtn.disabled = true;
      retryBtn.textContent = "Đang thử lại...";
      await onRetry();
    });
  }
}

function showAuthView(options = {}) {
  closeAllOverlays();
  state.user = null;
  state.navigationToken += 1;
  const mainContent = document.getElementById("main-content");
  if (mainContent) mainContent.innerHTML = "";
  document.getElementById("app-view").hidden = true;
  document.getElementById("auth-view").hidden = false;
  if (options.networkError) {
    renderBootstrapNetworkBanner(options.networkError, () => checkSession());
  } else {
    clearBootstrapNetworkBanner();
  }
}

function showAppView(user) {
  clearBootstrapNetworkBanner();
  state.user = user;
  state.handlingUnauthorized = false;
  resetUnauthorizedState();
  document.getElementById("auth-view").hidden = true;
  document.getElementById("app-view").hidden = false;
  navigateFromHash();
}

function handleUnauthorized() {
  if (!state.user || state.handlingUnauthorized) return;
  state.handlingUnauthorized = true;
  showAuthView();
  showToast("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.", "warning");
}

function renderRouteError(container, err, onRetry) {
  const network = isNetworkError(err);
  const title = network ? "Không thể kết nối tới máy chủ" : "Không thể tải nội dung trang";
  const detail = escapeHtml(err?.message || "Đã xảy ra lỗi khi tải dữ liệu. Vui lòng thử lại.");
  container.innerHTML = `
    <div class="banner banner-danger" role="alert" data-error-type="${network ? "network" : "request"}">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;width:100%;">
        <div>
          <strong>${title}</strong>
          <div>${detail}</div>
        </div>
        <button type="button" class="btn ${network ? "btn-primary" : "btn-outline"} btn-sm" data-retry-route>Thử lại</button>
      </div>
    </div>
  `;
  const retryBtn = container.querySelector("[data-retry-route]");
  if (retryBtn) {
    retryBtn.addEventListener("click", () => {
      retryBtn.disabled = true;
      retryBtn.textContent = "Đang thử lại...";
      onRetry();
    });
  }
}

async function navigateFromHash() {
  if (!state.user) return;
  const navId = ++state.navigationToken;
  const rawHash = window.location.hash || "#dashboard";
  const requested = rawHash.replace(/^#/, "").split("?")[0] || "dashboard";
  const route = resolveAuthorizedRoute(state.user.role, rawHash);
  if (route !== requested) {
    if (window.history && typeof window.history.replaceState === "function") {
      window.history.replaceState(null, "", `#${route}`);
    } else {
      window.location.hash = `#${route}`;
    }
  }
  state.currentRoute = route;
  renderSidebar(state.user);

  const [title, subtitle] = ROUTE_META[route] || ["BlueMoon AMS", ""];
  document.getElementById("page-title").textContent = title;
  document.getElementById("page-subtitle").textContent = subtitle;

  const container = document.getElementById("main-content");
  container.innerHTML = `<div class="card"><div class="empty-state">Đang tải dữ liệu...</div></div>`;

  const ctx = {
    user: state.user,
    refreshUser: async () => {
      const me = await apiRequest("/api/auth/me");
      if (!state.user) return;
      state.user = me.user;
      renderSidebar(state.user);
    },
    navigate: (target) => {
      window.location.hash = `#${target}`;
    },
  };

  try {
    if (route === "dashboard") await renderDashboardView(container, ctx);
    else if (route === "households") await renderHouseholdsView(container, ctx);
    else if (route === "billing") await renderBillingView(container, ctx);
    else if (route === "reports") await renderReportsView(container, ctx);
    else if (route === "tickets") await renderTicketsView(container, ctx);
    else if (route === "notifications") await renderNotificationsView(container, ctx);
    else if (route === "accounts") await renderAccountsView(container, ctx);
    else if (route === "system") await renderSystemView(container, ctx);
    else if (route === "profile") await renderProfileView(container, ctx);
  } catch (err) {
    if (navId !== state.navigationToken || !state.user) return;
    if (err && err.status === 401) return;
    renderRouteError(container, err, () => navigateFromHash());
  }
}

function wireAuthForms() {
  const loginForm = document.getElementById("login-form");
  const regForm = document.getElementById("register-form");
  const tabs = document.querySelectorAll("[data-auth-tab]");

  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.authTab;
      tabs.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      loginForm.hidden = target !== "login";
      regForm.hidden = target !== "register";
      clearFormErrors(loginForm);
      clearFormErrors(regForm);
    });
  });

  document.querySelectorAll("[data-demo-user]").forEach((btn) => {
    btn.addEventListener("click", () => {
      tabs[0].click();
      document.getElementById("login-username").value = btn.dataset.demoUser;
      document.getElementById("login-password").value = "BlueMoon@2026";
      clearFormErrors(loginForm);
    });
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(loginForm);
    const submitBtn = document.getElementById("login-submit-btn");
    submitBtn.disabled = true;
    try {
      const payload = {
        username: loginForm.username.value,
        password: loginForm.password.value,
      };
      const res = await apiRequest("/api/auth/login", { method: "POST", body: payload, skipAuthRedirect: true });
      showToast(`Xin chào ${res.user.full_name}!`, "success");
      if (window.history && typeof window.history.replaceState === "function") {
        window.history.replaceState(null, "", "#dashboard");
      } else {
        window.location.hash = "#dashboard";
      }
      showAppView(res.user);
    } catch (err) {
      showFormError(loginForm, err.message, err.field);
    } finally {
      submitBtn.disabled = false;
    }
  });

  regForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(regForm);
    const submitBtn = document.getElementById("register-submit-btn");
    submitBtn.disabled = true;
    try {
      const payload = {
        username: regForm.username.value,
        full_name: regForm.full_name.value,
        household_code: regForm.household_code.value,
        phone: regForm.phone.value,
        email: regForm.email.value,
        password: regForm.password.value,
        confirm_password: regForm.confirm_password.value,
      };
      const res = await apiRequest("/api/auth/register", { method: "POST", body: payload, skipAuthRedirect: true });
      const alertBox = document.getElementById("register-alert");
      alertBox.textContent = res.message;
      alertBox.classList.add("success");
      alertBox.hidden = false;
      regForm.reset();
      showToast("Đã gửi yêu cầu đăng ký tài khoản.", "success");
    } catch (err) {
      showFormError(regForm, err.message, err.field);
    } finally {
      submitBtn.disabled = false;
    }
  });
}

function wireShellControls() {
  document.getElementById("app-modal-close").addEventListener("click", closeModal);
  document.getElementById("sidebar-open-btn").addEventListener("click", () => {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebar-backdrop").hidden = false;
  });
  document.getElementById("sidebar-close-btn").addEventListener("click", closeMobileSidebar);
  document.getElementById("sidebar-backdrop").addEventListener("click", closeMobileSidebar);

  document.getElementById("logout-btn").addEventListener("click", async () => {
    try {
      await apiRequest("/api/auth/logout", { method: "POST", skipAuthRedirect: true });
    } catch {
      // ignore
    }
    showToast("Đã đăng xuất.", "info");
    showAuthView();
  });

  window.addEventListener("hashchange", () => {
    if (state.user) navigateFromHash();
  });

  setUnauthorizedHandler(handleUnauthorized);
}

async function checkSession() {
  try {
    const res = await apiRequest("/api/auth/me", { skipAuthRedirect: true });
    showAppView(res.user);
  } catch (err) {
    if (isNetworkError(err)) {
      showAuthView({ networkError: err.message });
    } else {
      showAuthView();
    }
  }
}

async function bootstrap() {
  wireAuthForms();
  wireShellControls();
  await checkSession();
}

if (typeof document !== "undefined" && document.getElementById("auth-view")) {
  bootstrap();
}
