/* ============================================================
   EduVerify 2.0 — Main JavaScript (SPA Controller)
   ============================================================ */

'use strict';

/* ── State ── */
const App = {
  role: null,       // 'super_admin' | 'college' | 'student' | null
  user: {},         // session info
  certs: [],        // cached certificates for college
  colleges: [],     // cached colleges for super_admin
  currentPage: null,
  theme: localStorage.getItem('ev_theme') || 'dark',
  qrScanner: null,
};

/* ── DOM ready ── */
document.addEventListener('DOMContentLoaded', () => {
  applyTheme(App.theme);
  checkSession();
  bindGlobalEvents();
});

/* ====================================================
   THEME
   ==================================================== */
function applyTheme(t) {
  App.theme = t;
  document.documentElement.setAttribute('data-theme', t);
  localStorage.setItem('ev_theme', t);
  document.querySelectorAll('.theme-toggle').forEach(btn => {
    btn.textContent = t === 'dark' ? '☀️' : '🌙';
  });
}
function toggleTheme() { applyTheme(App.theme === 'dark' ? 'light' : 'dark'); }

/* ====================================================
   SESSION CHECK
   ==================================================== */
async function checkSession() {
  // Check URL for verify page shortcut
  const urlParams = new URLSearchParams(window.location.search);
  const page = urlParams.get('page');
  const certId = urlParams.get('cert_id');

  if (page === 'verify') {
    showPublicVerify();
    if (certId) {
      setTimeout(() => verifyCertificate(certId), 400);
    }
    return;
  }

  // Restore session via dedicated endpoint
  try {
    const res = await api('GET', 'api/get_session');
    if (res.success) {
      if (res.role === 'super_admin') {
        App.role = 'super_admin';
        App.user = { username: res.username };
        showDashboard('super_admin');
        return;
      }
      if (res.role === 'college') {
        App.role = 'college';
        App.user = { college_id: res.college_id, college_name: res.college_name };
        showDashboard('college');
        return;
      }
      if (res.role === 'student' && res.certificate) {
        App.role = 'student';
        showStudentView(res.certificate);
        return;
      }
    }
  } catch(e) { console.log('Session check failed:', e); }

  showLanding();
}

/* ====================================================
   API HELPER
   ==================================================== */
async function api(method, url, body = null, isFormData = false) {
  const opts = {
    method,
    credentials: 'same-origin',
    headers: isFormData ? {} : { 'Content-Type': 'application/json' },
  };
  if (body) opts.body = isFormData ? body : JSON.stringify(body);
  const res = await fetch(url, opts);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

/* ====================================================
   SCREEN SWITCHER
   ==================================================== */
function hideAllScreens() {
  document.querySelectorAll('.auth-screen, .dashboard-screen, .verify-screen, .student-cert-page')
    .forEach(s => s.classList.remove('active'));
}

function showLanding() {
  hideAllScreens();
  document.getElementById('screen-landing').classList.add('active');
}

function showLoginScreen(tab) {
  hideAllScreens();
  document.getElementById('screen-login').classList.add('active');
  if (tab) switchAuthTab(tab);
}

function showPublicVerify() {
  hideAllScreens();
  document.getElementById('screen-verify').classList.add('active');
  stopQRScanner();
}

function showStudentView(cert) {
  hideAllScreens();
  App.role = 'student';
  App.user.certificate = cert;
  const screen = document.getElementById('screen-student');
  screen.classList.add('active');
  renderStudentCertificate(cert);
}

function showDashboard(role) {
  hideAllScreens();
  App.role = role;
  const screen = document.getElementById('screen-dashboard');
  screen.classList.add('active');

  // Build sidebar
  buildSidebar(role);

  // Load default page
  if (role === 'super_admin') navigateTo('sa-colleges');
  else if (role === 'college') navigateTo('col-dashboard');
}

/* ====================================================
   SIDEBAR BUILDER
   ==================================================== */
function buildSidebar(role) {
  const nav = document.getElementById('sidebar-nav');
  const footer = document.getElementById('sidebar-footer');

  let items = [];
  if (role === 'super_admin') {
    items = [
      { id:'sa-colleges',    icon:'🏫', label:'Colleges' },
      { id:'sa-certificates',icon:'📜', label:'All Certificates' },
      { id:'sa-stats',       icon:'📊', label:'Platform Stats' },
    ];
    footer.innerHTML = `
      <div class="sidebar-avatar">👑</div>
      <div class="sidebar-user-info">
        <div class="sidebar-user-name">Super Admin</div>
        <div class="sidebar-user-sub">EduVerify Owner</div>
      </div>
      <button class="btn btn-ghost btn-icon btn-sm" onclick="logout()" title="Logout">🚪</button>`;
  } else if (role === 'college') {
    const cname = App.user.college_name || 'College';
    items = [
      { id:'col-dashboard',  icon:'📊', label:'Dashboard' },
      { id:'col-certificates',icon:'📜',label:'Certificates' },
      { id:'col-add',        icon:'➕', label:'Add Certificate' },
      { id:'col-bulk',       icon:'📂', label:'Bulk Import' },
      { id:'col-password',   icon:'🔑', label:'Change Password' },
    ];
    footer.innerHTML = `
      <div class="sidebar-avatar">🏫</div>
      <div class="sidebar-user-info">
        <div class="sidebar-user-name">${escHtml(cname)}</div>
        <div class="sidebar-user-sub">College Account</div>
      </div>
      <button class="btn btn-ghost btn-icon btn-sm" onclick="logout()" title="Logout">🚪</button>`;
  }

  nav.innerHTML = items.map(i => `
    <button class="nav-item" id="nav-${i.id}" onclick="navigateTo('${i.id}')">
      <span class="nav-icon">${i.icon}</span>${escHtml(i.label)}
    </button>`).join('');

  // Theme toggle in topbar
  document.querySelectorAll('.theme-toggle').forEach(btn => {
    btn.textContent = App.theme === 'dark' ? '☀️' : '🌙';
  });
}

/* ====================================================
   PAGE NAVIGATION
   ==================================================== */
function navigateTo(page) {
  App.currentPage = page;

  // Update nav active state
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  const navBtn = document.getElementById(`nav-${page}`);
  if (navBtn) navBtn.classList.add('active');

  // Hide all page sections
  document.querySelectorAll('.page-section').forEach(s => s.classList.remove('active'));

  // Show target section (create if needed)
  let section = document.getElementById(`page-${page}`);
  if (!section) {
    section = document.createElement('div');
    section.id = `page-${page}`;
    section.className = 'page-section';
    document.getElementById('page-container').appendChild(section);
  }
  section.classList.add('active');

  // Render page
  renderPage(page, section);

  // Update topbar title
  const titles = {
    'sa-colleges':     'Colleges',
    'sa-certificates': 'All Certificates',
    'sa-stats':        'Platform Stats',
    'col-dashboard':   'Dashboard',
    'col-certificates':'Certificates',
    'col-add':         'Add Certificate',
    'col-bulk':        'Bulk Import',
    'col-password':    'Change Password',
  };
  const topbarTitle = document.getElementById('topbar-title');
  if (topbarTitle) topbarTitle.textContent = titles[page] || 'EduVerify 2.0';

  closeSidebarMobile();
}

async function renderPage(page, el) {
  switch(page) {
    case 'sa-colleges':     await renderSAColleges(el); break;
    case 'sa-certificates': await renderSACertificates(el); break;
    case 'sa-stats':        await renderSAStats(el); break;
    case 'col-dashboard':   await renderColDashboard(el); break;
    case 'col-certificates':await renderColCertificates(el); break;
    case 'col-add':         renderColAdd(el); break;
    case 'col-bulk':        renderColBulk(el); break;
    case 'col-password':    renderColPassword(el); break;
    default: el.innerHTML = '<p class="text-muted">Page not found.</p>';
  }
}

/* ====================================================
   ──── SUPER ADMIN PAGES ────
   ==================================================== */

/* SA: Colleges */
async function renderSAColleges(el) {
  el.innerHTML = loadingHTML('Loading colleges…');
  try {
    const res = await api('GET', 'api/get_colleges');
    if (!res.success) throw new Error(res.message);
    App.colleges = res.colleges;
    const stats = res.stats;
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title">Colleges</div>
        <div class="page-subtitle">Manage all college accounts on the platform</div>
      </div>
      <div class="stats-grid" style="grid-template-columns:repeat(3,1fr)">
        <div class="stat-card purple"><div class="stat-card-glow"></div><div class="stat-card-icon">🏫</div><div class="stat-card-value">${stats.total_colleges}</div><div class="stat-card-label">Total Colleges</div></div>
        <div class="stat-card green"><div class="stat-card-glow"></div><div class="stat-card-icon">✅</div><div class="stat-card-value">${stats.active_colleges}</div><div class="stat-card-label">Active Colleges</div></div>
        <div class="stat-card blue"><div class="stat-card-glow"></div><div class="stat-card-icon">📜</div><div class="stat-card-value">${stats.total_certs}</div><div class="stat-card-label">Total Certificates</div></div>
      </div>
      <div class="card">
        <div class="card-header">
          <div class="card-title">College Accounts</div>
          <div class="card-actions">
            <div class="search-bar"><span class="search-icon">🔍</span><input type="text" id="college-search" placeholder="Search colleges…" oninput="filterColleges()"></div>
            <button class="btn btn-primary btn-sm" onclick="openAddCollegeModal()">➕ Add College</button>
          </div>
        </div>
        <div class="table-wrapper" id="colleges-table-wrap">
          ${renderCollegesTable(App.colleges)}
        </div>
      </div>`;
  } catch(e) {
    el.innerHTML = errorHTML(e.message);
  }
}

function renderCollegesTable(colleges) {
  if (!colleges.length) return emptyStateHTML('🏫', 'No colleges yet', 'Add the first college using the button above.');
  return `<table>
    <thead><tr>
      <th>#</th><th>College Name</th><th>Email</th><th>Username</th><th>Certs</th><th>Status</th><th>Actions</th>
    </tr></thead>
    <tbody>
      ${colleges.map((c,i) => `
        <tr>
          <td class="text-muted text-sm">${i+1}</td>
          <td class="td-name">${escHtml(c.college_name)}</td>
          <td class="text-muted text-sm">${escHtml(c.official_email)}</td>
          <td class="td-mono">${escHtml(c.username)}</td>
          <td><span class="badge badge-accent">${c.total_certificates}</span></td>
          <td><span class="badge ${c.status==='active'?'badge-success':'badge-danger'}">${c.status==='active'?'● Active':'○ Inactive'}</span></td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button class="btn btn-secondary btn-sm" onclick="openEditCollegeModal(${c.id})">✏️ Edit</button>
              <button class="btn btn-sm ${c.status==='active'?'btn-danger':'btn-success'}" onclick="toggleCollegeStatus(${c.id})">${c.status==='active'?'🚫 Deactivate':'✅ Activate'}</button>
              <button class="btn btn-secondary btn-sm" onclick="openResetPasswordModal(${c.id})">🔑 Reset Pwd</button>
            </div>
          </td>
        </tr>`).join('')}
    </tbody>
  </table>`;
}

function filterColleges() {
  const q = document.getElementById('college-search').value.toLowerCase();
  const filtered = App.colleges.filter(c =>
    c.college_name.toLowerCase().includes(q) ||
    c.official_email.toLowerCase().includes(q) ||
    c.username.toLowerCase().includes(q)
  );
  document.getElementById('colleges-table-wrap').innerHTML = renderCollegesTable(filtered);
}

function openAddCollegeModal() {
  openModal('modal-add-college', `
    <div class="modal-header">
      <div class="modal-title">Add New College</div>
      <button class="modal-close" onclick="closeModal('modal-add-college')">✕</button>
    </div>
    <div class="modal-body">
      <div class="form-group"><label class="form-label">College Name <span class="req">*</span></label><input class="form-control" id="ac-name" placeholder="e.g. Greenfield Institute of Technology"></div>
      <div class="form-group"><label class="form-label">Official Email <span class="req">*</span></label><input class="form-control" id="ac-email" type="email" placeholder="admin@college.edu"></div>
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Username <span class="req">*</span></label><input class="form-control" id="ac-username" placeholder="e.g. greenfield"></div>
        <div class="form-group"><label class="form-label">Password <span class="req">*</span></label><input class="form-control" id="ac-password" type="password" placeholder="Min 8 characters"></div>
      </div>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal('modal-add-college')">Cancel</button>
      <button class="btn btn-primary" onclick="submitAddCollege()">➕ Add College</button>
    </div>`);
}

async function submitAddCollege() {
  const body = {
    college_name:   val('ac-name'),
    official_email: val('ac-email'),
    username:       val('ac-username'),
    password:       val('ac-password'),
  };
  if (!body.college_name || !body.official_email || !body.username || !body.password) {
    return toast('error', 'All fields required.');
  }
  try {
    const res = await api('POST', 'api/add_college', body);
    if (!res.success) throw new Error(res.message);
    toast('success', 'College added successfully!');
    closeModal('modal-add-college');
    navigateTo('sa-colleges');
  } catch(e) { toast('error', e.message); }
}

function openEditCollegeModal(id) {
  const c = App.colleges.find(x => x.id == id);
  if (!c) return;
  openModal('modal-edit-college', `
    <div class="modal-header">
      <div class="modal-title">Edit College</div>
      <button class="modal-close" onclick="closeModal('modal-edit-college')">✕</button>
    </div>
    <div class="modal-body">
      <div class="form-group"><label class="form-label">College Name <span class="req">*</span></label><input class="form-control" id="ec-name" value="${escHtml(c.college_name)}"></div>
      <div class="form-group"><label class="form-label">Official Email <span class="req">*</span></label><input class="form-control" id="ec-email" type="email" value="${escHtml(c.official_email)}"></div>
      <div class="form-group"><label class="form-label">Username <span class="req">*</span></label><input class="form-control" id="ec-username" value="${escHtml(c.username)}"></div>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal('modal-edit-college')">Cancel</button>
      <button class="btn btn-primary" onclick="submitEditCollege(${id})">💾 Save Changes</button>
    </div>`);
}

async function submitEditCollege(id) {
  const body = { id, college_name: val('ec-name'), official_email: val('ec-email'), username: val('ec-username') };
  if (!body.college_name || !body.official_email || !body.username) return toast('error','All fields required.');
  try {
    const res = await api('POST','api/update_college', body);
    if (!res.success) throw new Error(res.message);
    toast('success','College updated!');
    closeModal('modal-edit-college');
    navigateTo('sa-colleges');
  } catch(e) { toast('error', e.message); }
}

async function toggleCollegeStatus(id) {
  const c = App.colleges.find(x => x.id == id);
  if (!c) return;
  const action = c.status === 'active' ? 'deactivate' : 'activate';
  if (!confirm(`Are you sure you want to ${action} "${c.college_name}"?`)) return;
  try {
    const res = await api('POST','api/toggle_college_status',{id});
    if (!res.success) throw new Error(res.message);
    toast('success', `College ${res.new_status === 'active' ? 'activated' : 'deactivated'}.`);
    navigateTo('sa-colleges');
  } catch(e) { toast('error', e.message); }
}

function openResetPasswordModal(id) {
  const c = App.colleges.find(x => x.id == id);
  if (!c) return;
  openModal('modal-reset-pwd', `
    <div class="modal-header">
      <div class="modal-title">Reset Password — ${escHtml(c.college_name)}</div>
      <button class="modal-close" onclick="closeModal('modal-reset-pwd')">✕</button>
    </div>
    <div class="modal-body">
      <div class="form-group"><label class="form-label">New Password <span class="req">*</span></label><input class="form-control" id="rp-pass" type="password" placeholder="Min 8 characters"></div>
      <div class="form-group"><label class="form-label">Confirm Password <span class="req">*</span></label><input class="form-control" id="rp-confirm" type="password" placeholder="Repeat new password"></div>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal('modal-reset-pwd')">Cancel</button>
      <button class="btn btn-primary" onclick="submitResetPassword(${id})">🔑 Reset Password</button>
    </div>`);
}

async function submitResetPassword(id) {
  const p = val('rp-pass'), c2 = val('rp-confirm');
  if (!p) return toast('error','Password required.');
  if (p !== c2) return toast('error','Passwords do not match.');
  if (p.length < 8) return toast('error','Minimum 8 characters.');
  try {
    const res = await api('POST','api/reset_college_password',{id, new_password: p});
    if (!res.success) throw new Error(res.message);
    toast('success','Password reset successfully!');
    closeModal('modal-reset-pwd');
  } catch(e) { toast('error', e.message); }
}

/* SA: All Certificates */
async function renderSACertificates(el) {
  el.innerHTML = loadingHTML('Loading certificates…');
  try {
    const res = await api('GET','api/get_certificates');
    if (!res.success) throw new Error(res.message);
    const certs = res.certificates || [];
    el.innerHTML = `
      <div class="page-header"><div class="page-title">All Certificates</div><div class="page-subtitle">View all certificates issued across the platform</div></div>
      <div class="card">
        <div class="card-header">
          <div class="card-title">Certificates (${certs.length})</div>
          <div class="search-bar"><span class="search-icon">🔍</span><input type="text" id="cert-search-sa" placeholder="Search…" oninput="filterSACerts()" data-certs='${escHtml(JSON.stringify(certs))}'></div>
        </div>
        <div class="table-wrapper" id="sa-certs-table">
          ${renderCertsTable(certs, 'sa')}
        </div>
      </div>`;
    window._saCertsAll = certs;
  } catch(e) { el.innerHTML = errorHTML(e.message); }
}

function filterSACerts() {
  const q = document.getElementById('cert-search-sa').value.toLowerCase();
  const filtered = (window._saCertsAll||[]).filter(c =>
    c.student_name.toLowerCase().includes(q) ||
    c.certificate_id.toLowerCase().includes(q) ||
    c.college_name.toLowerCase().includes(q) ||
    c.course.toLowerCase().includes(q)
  );
  document.getElementById('sa-certs-table').innerHTML = renderCertsTable(filtered,'sa');
}

/* SA: Stats */
async function renderSAStats(el) {
  el.innerHTML = loadingHTML('Loading stats…');
  try {
    const res = await api('GET','api/get_colleges');
    const stats = res.stats || {};
    const certRes = await api('GET','api/get_certificates');
    const certs = certRes.certificates || [];
    const degreeCount = {};
    certs.forEach(c => { degreeCount[c.degree_type] = (degreeCount[c.degree_type]||0)+1; });

    el.innerHTML = `
      <div class="page-header"><div class="page-title">Platform Statistics</div><div class="page-subtitle">Overview of EduVerify 2.0 platform usage</div></div>
      <div class="stats-grid">
        <div class="stat-card purple"><div class="stat-card-glow"></div><div class="stat-card-icon">🏫</div><div class="stat-card-value">${stats.total_colleges||0}</div><div class="stat-card-label">Total Colleges</div></div>
        <div class="stat-card green"><div class="stat-card-glow"></div><div class="stat-card-icon">✅</div><div class="stat-card-value">${stats.active_colleges||0}</div><div class="stat-card-label">Active Colleges</div></div>
        <div class="stat-card blue"><div class="stat-card-glow"></div><div class="stat-card-icon">📜</div><div class="stat-card-value">${stats.total_certs||0}</div><div class="stat-card-label">Total Certificates</div></div>
        <div class="stat-card amber"><div class="stat-card-glow"></div><div class="stat-card-icon">🏛️</div><div class="stat-card-value">${(stats.total_colleges||0)-(stats.active_colleges||0)}</div><div class="stat-card-label">Inactive Colleges</div></div>
      </div>
      <div class="card mt-16">
        <div class="card-header"><div class="card-title">Certificates by Degree Type</div></div>
        ${Object.keys(degreeCount).length ? `<div class="table-wrapper"><table>
          <thead><tr><th>Degree Type</th><th>Count</th></tr></thead>
          <tbody>${Object.entries(degreeCount).sort((a,b)=>b[1]-a[1]).map(([k,v])=>`
            <tr><td class="td-name">${escHtml(k)}</td><td><span class="badge badge-accent">${v}</span></td></tr>`).join('')}
          </tbody>
        </table></div>` : emptyStateHTML('📊','No certificates yet','')}
      </div>`;
  } catch(e) { el.innerHTML = errorHTML(e.message); }
}

/* ====================================================
   ──── COLLEGE PAGES ────
   ==================================================== */

/* College: Dashboard */
async function renderColDashboard(el) {
  el.innerHTML = loadingHTML('Loading dashboard…');
  try {
    const res = await api('GET','api/get_certificates');
    if (!res.success) throw new Error(res.message);
    App.certs = res.certificates || [];
    const total = App.certs.length;
    const thisYear = new Date().getFullYear();
    const thisYearCerts = App.certs.filter(c => c.graduation_year == thisYear).length;
    const recent = App.certs.slice(0,5);

    el.innerHTML = `
      <div class="page-header">
        <div class="page-title">Welcome back 👋</div>
        <div class="page-subtitle">${escHtml(App.user.college_name||'')} · Manage your certificates</div>
      </div>
      <div class="stats-grid">
        <div class="stat-card purple"><div class="stat-card-glow"></div><div class="stat-card-icon">📜</div><div class="stat-card-value">${total}</div><div class="stat-card-label">Total Certificates</div></div>
        <div class="stat-card green"><div class="stat-card-glow"></div><div class="stat-card-icon">🎓</div><div class="stat-card-value">${thisYearCerts}</div><div class="stat-card-label">Issued This Year</div></div>
        <div class="stat-card blue"><div class="stat-card-glow"></div><div class="stat-card-icon">✅</div><div class="stat-card-value">${total}</div><div class="stat-card-label">Verified Available</div></div>
      </div>
      <div class="card">
        <div class="card-header">
          <div class="card-title">Recent Certificates</div>
          <button class="btn btn-secondary btn-sm" onclick="navigateTo('col-certificates')">View All →</button>
        </div>
        ${recent.length ? `<div class="table-wrapper">${renderCertsTable(recent,'college')}</div>` : emptyStateHTML('📜','No certificates yet','Add your first certificate using the sidebar.')}
      </div>`;
  } catch(e) { el.innerHTML = errorHTML(e.message); }
}

/* College: Certificates */
async function renderColCertificates(el) {
  el.innerHTML = loadingHTML('Loading certificates…');
  try {
    const res = await api('GET','api/get_certificates');
    if (!res.success) throw new Error(res.message);
    App.certs = res.certificates || [];
    window._colCertsAll = App.certs;
    window._selectedCertIds = new Set();
    el.innerHTML = `
      <div class="page-header"><div class="page-title">Certificates</div><div class="page-subtitle">All certificates issued by your college</div></div>
      <div class="card">
        <div class="card-header">
          <div class="card-title">Certificates (${App.certs.length})</div>
          <div class="card-actions">
            <div class="search-bar"><span class="search-icon">🔍</span><input type="text" id="col-cert-search" placeholder="Search…" oninput="filterColCerts()"></div>
            <button class="btn btn-secondary btn-sm" onclick="exportCSV()">⬇️ Export CSV</button>
            <button class="btn btn-primary btn-sm" onclick="navigateTo('col-add')">➕ Add</button>
          </div>
        </div>
        <!-- Bulk Action Bar (hidden until selection) -->
        <div id="bulk-action-bar" style="display:none;padding:12px 16px;background:var(--accent-dim);border-bottom:1px solid var(--accent-border);display:none;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
          <div style="font-size:13px;font-weight:600;color:var(--accent-light);">
            <span id="selected-count">0</span> student(s) selected
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-secondary btn-sm" onclick="clearAllSelections()">✕ Clear Selection</button>
            <button class="btn btn-primary btn-sm" onclick="sendBulkEmail()">📧 Send Email to Selected</button>
          </div>
        </div>
        <div class="table-wrapper" id="col-certs-table">
          ${renderCertsTable(App.certs,'college')}
        </div>
      </div>`;
  } catch(e) { el.innerHTML = errorHTML(e.message); }
}

function filterColCerts() {
  const q = document.getElementById('col-cert-search').value.toLowerCase();
  const filtered = (window._colCertsAll||[]).filter(c =>
    c.student_name.toLowerCase().includes(q) ||
    c.certificate_id.toLowerCase().includes(q) ||
    c.student_id.toLowerCase().includes(q) ||
    c.course.toLowerCase().includes(q)
  );
  document.getElementById('col-certs-table').innerHTML = renderCertsTable(filtered,'college');
}

function renderCertsTable(certs, mode) {
  if (!certs || !certs.length) return emptyStateHTML('📜','No certificates found','Try adjusting your search or add new certificates.');
  const isAdmin = mode === 'sa';
  return `<table>
    <thead><tr>
      ${!isAdmin ? `<th style="width:40px;text-align:center;">
        <input type="checkbox" id="select-all-chk" title="Select All"
          onchange="toggleSelectAll(this.checked)"
          style="width:16px;height:16px;cursor:pointer;accent-color:var(--accent);">
      </th>` : ''}
      ${isAdmin ? '<th>College</th>' : ''}
      <th>Student Name</th>
      <th>Degree</th>
      <th>Course</th>
      <th>Year</th>
      <th>Certificate ID</th>
      <th>Student ID</th>
      ${!isAdmin ? '<th>Actions</th>' : ''}
    </tr></thead>
    <tbody>
      ${certs.map(c => `
        <tr id="cert-row-${c.id}">
          ${!isAdmin ? `<td style="text-align:center;">
            <input type="checkbox" class="cert-checkbox" data-id="${c.id}"
              onchange="toggleCertSelection(${c.id}, this.checked)"
              style="width:16px;height:16px;cursor:pointer;accent-color:var(--accent);">
          </td>` : ''}
          ${isAdmin ? `<td class="text-sm text-muted">${escHtml(c.college_name||'')}</td>` : ''}
          <td class="td-name">${escHtml(c.student_name)}</td>
          <td><span class="badge badge-accent">${escHtml(c.degree_type)}</span></td>
          <td class="text-muted">${escHtml(c.course)}</td>
          <td>${c.graduation_year}</td>
          <td class="td-mono">${escHtml(c.certificate_id)}</td>
          <td class="td-mono text-sm">${escHtml(c.student_id)}</td>
          ${!isAdmin ? `<td>
            <div style="display:flex;gap:5px;flex-wrap:wrap;">
              <button class="btn btn-secondary btn-sm" onclick='openViewCertModal(${JSON.stringify(c)})'>👁 View</button>
              <button class="btn btn-secondary btn-sm" onclick='openEditCertModal(${JSON.stringify(c)})'>✏️</button>
              <button class="btn btn-secondary btn-sm" onclick="sendEmail(${c.id})">📧</button>
              <button class="btn btn-secondary btn-sm" onclick="shareWhatsApp(${c.id})">💬</button>
              <button class="btn btn-danger btn-sm" onclick="deleteCert(${c.id})">🗑</button>
            </div>
          </td>` : ''}
        </tr>`).join('')}
    </tbody>
  </table>`;
}

/* College: Add Certificate */
function renderColAdd(el) {
  el.innerHTML = `
    <div class="page-header"><div class="page-title">Add Certificate</div><div class="page-subtitle">Issue a new graduation certificate</div></div>
    <div class="card" style="max-width:720px;">
      <div class="card-title mb-16">Certificate Details</div>
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Student Name <span class="req">*</span></label><input class="form-control" id="add-sname" placeholder="Full name"></div>
        <div class="form-group"><label class="form-label">Student Email <span class="req">*</span></label><input class="form-control" id="add-semail" type="email" placeholder="student@email.com"></div>
      </div>
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Phone (optional)</label><input class="form-control" id="add-sphone" placeholder="+91 98765 43210"></div>
        <div class="form-group"><label class="form-label">Degree Type <span class="req">*</span></label>
          <select class="form-control" id="add-degree">
            <option value="">Select degree…</option>
            ${['B.Tech','M.Tech','MBA','MCA','B.Sc','M.Sc','B.Com','M.Com','BCA','BBA','B.A','M.A','Ph.D','B.Pharm','M.Pharm','LLB','LLM'].map(d=>`<option>${d}</option>`).join('')}
          </select>
        </div>
      </div>
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Course / Specialisation <span class="req">*</span></label><input class="form-control" id="add-course" placeholder="e.g. Computer Science Engineering"></div>
        <div class="form-group"><label class="form-label">Graduation Year <span class="req">*</span></label><input class="form-control" id="add-year" type="number" min="2000" max="2099" value="${new Date().getFullYear()}"></div>
      </div>
      <div class="form-group"><label class="form-label">Issue Date <span class="req">*</span></label><input class="form-control" id="add-idate" type="date" value="${new Date().toISOString().slice(0,10)}"></div>
      <div class="form-group">
        <label class="form-label">Certificate Template</label>
        <div class="template-grid">
          ${[{id:'classic',icon:'📜',name:'Classic',desc:'Traditional gold border design'},
             {id:'modern',icon:'🌑',name:'Modern',desc:'Dark glassmorphism style'},
             {id:'royal', icon:'👑',name:'Royal', desc:'Premium gold-on-black theme'},
             {id:'minimal',icon:'⬜',name:'Minimal',desc:'Clean black & white layout'}
            ].map(t=>`<div class="template-option ${t.id==='classic'?'selected':''}" id="tmpl-${t.id}" onclick="selectTemplate('${t.id}')">
              <div class="tmpl-icon">${t.icon}</div>
              <div class="tmpl-name">${t.name}</div>
              <div class="tmpl-desc">${t.desc}</div>
            </div>`).join('')}
        </div>
      </div>
      <input type="hidden" id="add-template" value="classic">
      <div style="display:flex;gap:12px;margin-top:8px;">
        <button class="btn btn-primary btn-lg" onclick="submitAddCert()">✅ Issue Certificate</button>
        <button class="btn btn-secondary btn-lg" onclick="navigateTo('col-certificates')">Cancel</button>
      </div>
    </div>`;
}

function selectTemplate(id) {
  document.querySelectorAll('.template-option').forEach(o => o.classList.remove('selected'));
  document.getElementById(`tmpl-${id}`).classList.add('selected');
  document.getElementById('add-template').value = id;
}

async function submitAddCert() {
  const body = {
    student_name:    val('add-sname'),
    student_email:   val('add-semail'),
    student_phone:   val('add-sphone'),
    degree_type:     val('add-degree'),
    course:          val('add-course'),
    graduation_year: val('add-year'),
    issue_date:      val('add-idate'),
    template:        val('add-template'),
  };
  if (!body.student_name || !body.student_email || !body.degree_type || !body.course || !body.graduation_year || !body.issue_date) {
    return toast('error','Please fill all required fields.');
  }
  try {
    const res = await api('POST','api/add_certificate',body);
    if (!res.success) throw new Error(res.message);
    toast('success',`Certificate issued! Student ID: ${res.student_id}`);
    openModal('modal-cert-created', `
      <div class="modal-header"><div class="modal-title">🎉 Certificate Issued!</div><button class="modal-close" onclick="closeModal('modal-cert-created');navigateTo('col-certificates')">✕</button></div>
      <div class="modal-body">
        <p class="text-muted mb-16">Certificate successfully created. Share these IDs with the student:</p>
        <div class="card" style="background:var(--accent-dim);border-color:var(--accent-border);">
          <div class="form-label">🔑 Student ID (Private — share only with student)</div>
          <div class="td-mono fw-700" style="font-size:18px;color:var(--accent-light);margin-top:4px;">${res.student_id}</div>
        </div>
        <div class="card mt-12" style="background:var(--success-dim);border-color:rgba(34,197,94,0.3);">
          <div class="form-label">📋 Certificate ID (Public — for verification)</div>
          <div class="td-mono fw-700" style="font-size:18px;color:var(--success);margin-top:4px;">${res.certificate_id}</div>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-primary" onclick="closeModal('modal-cert-created');navigateTo('col-certificates')">View All Certificates</button>
      </div>`);
  } catch(e) { toast('error', e.message); }
}

/* College: View Certificate Modal */
function openViewCertModal(cert) {
  openModal('modal-view-cert', `
    <div class="modal-header">
      <div class="modal-title">Certificate Preview</div>
      <button class="modal-close" onclick="closeModal('modal-view-cert')">✕</button>
    </div>
    <div class="modal-body">
      <iframe src="api/render_certificate?cert_id=${encodeURIComponent(cert.certificate_id)}&t=${Date.now()}" style="width:100%;height:450px;border:1px solid var(--border);border-radius:var(--radius-sm);" loading='lazy'></iframe>
      <div class="cert-detail-grid mt-16">
        <div class="cert-detail-item"><div class="cert-detail-label">Student ID</div><div class="cert-detail-value td-mono">${escHtml(cert.student_id)}</div></div>
        <div class="cert-detail-item"><div class="cert-detail-label">Certificate ID</div><div class="cert-detail-value td-mono">${escHtml(cert.certificate_id)}</div></div>
        <div class="cert-detail-item"><div class="cert-detail-label">Email</div><div class="cert-detail-value">${escHtml(cert.student_email)}</div></div>
        <div class="cert-detail-item"><div class="cert-detail-label">Phone</div><div class="cert-detail-value">${escHtml(cert.student_phone||'—')}</div></div>
      </div>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal('modal-view-cert')">Close</button>
      <button class="btn btn-secondary" onclick="sendEmail(${cert.id});closeModal('modal-view-cert')">📧 Email</button>
      <button class="btn btn-primary" onclick="downloadCert('${cert.certificate_id}')">⬇️ Download PDF</button>
    </div>`, 'modal-lg');
}

/* College: Edit Certificate Modal */
function openEditCertModal(cert) {
  openModal('modal-edit-cert', `
    <div class="modal-header">
      <div class="modal-title">Edit Certificate</div>
      <button class="modal-close" onclick="closeModal('modal-edit-cert')">✕</button>
    </div>
    <div class="modal-body">
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Student Name <span class="req">*</span></label><input class="form-control" id="ec-sname" value="${escHtml(cert.student_name)}"></div>
        <div class="form-group"><label class="form-label">Student Email <span class="req">*</span></label><input class="form-control" id="ec-semail" type="email" value="${escHtml(cert.student_email)}"></div>
      </div>
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Phone</label><input class="form-control" id="ec-sphone" value="${escHtml(cert.student_phone||'')}"></div>
        <div class="form-group"><label class="form-label">Degree Type <span class="req">*</span></label>
          <select class="form-control" id="ec-degree">
            ${['B.Tech','M.Tech','MBA','MCA','B.Sc','M.Sc','B.Com','M.Com','BCA','BBA','B.A','M.A','Ph.D','B.Pharm','M.Pharm','LLB','LLM'].map(d=>`<option ${d===cert.degree_type?'selected':''}>${d}</option>`).join('')}
          </select>
        </div>
      </div>
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Course <span class="req">*</span></label><input class="form-control" id="ec-course" value="${escHtml(cert.course)}"></div>
        <div class="form-group"><label class="form-label">Graduation Year <span class="req">*</span></label><input class="form-control" id="ec-year" type="number" value="${cert.graduation_year}"></div>
      </div>
      <div class="grid-2">
        <div class="form-group"><label class="form-label">Issue Date <span class="req">*</span></label><input class="form-control" id="ec-idate" type="date" value="${cert.issue_date}"></div>
        <div class="form-group"><label class="form-label">Template</label>
          <select class="form-control" id="ec-template">
            ${['classic','modern','royal','minimal'].map(t=>`<option value="${t}" ${t===cert.template?'selected':''}>${t.charAt(0).toUpperCase()+t.slice(1)}</option>`).join('')}
          </select>
        </div>
      </div>
    </div>
    <div class="modal-footer">
      <button class="btn btn-secondary" onclick="closeModal('modal-edit-cert')">Cancel</button>
      <button class="btn btn-primary" onclick="submitEditCert(${cert.id})">💾 Save Changes</button>
    </div>`);
}

async function submitEditCert(id) {
  const body = {
    id,
    student_name:    val('ec-sname'),
    student_email:   val('ec-semail'),
    student_phone:   val('ec-sphone'),
    degree_type:     val('ec-degree'),
    course:          val('ec-course'),
    graduation_year: val('ec-year'),
    issue_date:      val('ec-idate'),
    template:        val('ec-template'),
  };
  if (!body.student_name || !body.student_email || !body.degree_type || !body.course || !body.graduation_year) {
    return toast('error','Fill all required fields.');
  }
  try {
    const res = await api('POST','api/update_certificate',body);
    if (!res.success) throw new Error(res.message);
    toast('success','Certificate updated!');
    closeModal('modal-edit-cert');
    navigateTo('col-certificates');
  } catch(e) { toast('error', e.message); }
}

async function deleteCert(id) {
  if (!confirm('Delete this certificate? This action cannot be undone.')) return;
  try {
    const res = await api('POST','api/delete_certificate',{id});
    if (!res.success) throw new Error(res.message);
    toast('success','Certificate deleted.');
    navigateTo('col-certificates');
  } catch(e) { toast('error', e.message); }
}

async function sendEmail(certId) {
  toast('info','Sending email…');
  try {
    const res = await api('POST','api/send_email',{cert_id: certId});
    if (!res.success) throw new Error(res.message);
    toast('success', res.message);
  } catch(e) { toast('error', e.message); }
}

async function shareWhatsApp(certId) {
  try {
    const res = await api('POST','api/share_whatsapp',{cert_id: certId});
    if (!res.success) throw new Error(res.message);
    window.open(res.whatsapp_url,'_blank');
  } catch(e) { toast('error', e.message); }
}

function downloadCert(certId) {
  if (!certId) {
    certId = App.user.certificate?.certificate_id;
  }
  if (!certId) return toast('error', 'No certificate selected.');

  const win = window.open(`api/render_certificate?cert_id=${encodeURIComponent(certId)}&download=1`, '_blank');
  if (!win) {
    toast('info', 'Please allow popups, then try again.');
  } else {
    toast('info', 'Press Ctrl+P → Change destination to "Save as PDF" → Save.');
  }
}

function exportCSV() {
  window.location.href = 'api/export_csv';
}

/* College: Bulk Import */
function renderColBulk(el) {
  el.innerHTML = `
    <div class="page-header"><div class="page-title">Bulk Import</div><div class="page-subtitle">Upload a CSV file to generate multiple certificates at once</div></div>
    <div class="card" style="max-width:640px;">
      <div class="card-title mb-16">Upload CSV File</div>
      <div class="upload-zone" id="upload-zone" onclick="document.getElementById('csv-input').click()" ondragover="event.preventDefault();this.classList.add('drag-over')" ondragleave="this.classList.remove('drag-over')" ondrop="handleDrop(event)">
        <div class="upload-zone-icon">📂</div>
        <p>Click to browse or drag & drop your CSV file</p>
        <span>Accepted format: .csv only</span>
      </div>
      <input type="file" id="csv-input" accept=".csv" style="display:none" onchange="handleFileSelect(event)">
      <div id="file-preview" class="mt-12"></div>
      <div class="card mt-16" style="background:var(--surface);">
        <div class="card-title mb-12" style="font-size:14px;">📋 Required CSV Columns</div>
        <div class="table-wrapper">
          <table>
            <thead><tr><th>Column</th><th>Required</th><th>Example</th></tr></thead>
            <tbody>
              ${[
                ['student_name','Yes','Rahul Sharma'],
                ['student_email','Yes','rahul@example.com'],
                ['student_phone','No','9876543210'],
                ['degree_type','Yes','B.Tech'],
                ['course','Yes','Computer Science'],
                ['graduation_year','Yes','2026'],
                ['issue_date','Yes','2026-06-01'],
                ['template','No','modern'],
              ].map(([col,req,ex])=>`<tr><td class="td-mono">${col}</td><td><span class="badge ${req==='Yes'?'badge-danger':'badge-neutral'}">${req}</span></td><td class="text-muted text-sm">${ex}</td></tr>`).join('')}
            </tbody>
          </table>
        </div>
        <button class="btn btn-secondary btn-sm mt-12" onclick="downloadSampleCSV()">⬇️ Download Sample CSV</button>
      </div>
      <div id="import-results" class="mt-16"></div>
    </div>`;
}

function handleFileSelect(e) {
  const file = e.target.files[0];
  if (file) previewAndUpload(file);
}
function handleDrop(e) {
  e.preventDefault();
  document.getElementById('upload-zone').classList.remove('drag-over');
  const file = e.dataTransfer.files[0];
  if (file) previewAndUpload(file);
}

async function previewAndUpload(file) {
  const preview = document.getElementById('file-preview');
  preview.innerHTML = `<div class="card" style="background:var(--success-dim);border-color:rgba(34,197,94,0.3);">
    <div style="display:flex;align-items:center;gap:10px;">
      <span style="font-size:24px;">📄</span>
      <div>
        <div class="fw-600">${escHtml(file.name)}</div>
        <div class="text-muted text-sm">${(file.size/1024).toFixed(1)} KB</div>
      </div>
      <button class="btn btn-primary btn-sm" style="margin-left:auto;" onclick="uploadBulkCSV()">📤 Import Now</button>
    </div>
  </div>`;
  window._pendingCSVFile = file;
}

async function uploadBulkCSV() {
  if (!window._pendingCSVFile) return toast('error','No file selected.');
  const fd = new FormData();
  fd.append('csv_file', window._pendingCSVFile);
  const resultsEl = document.getElementById('import-results');
  resultsEl.innerHTML = loadingHTML('Importing…');
  try {
    const res = await api('POST','api/import_bulk', fd, true);
    if (!res.success) throw new Error(res.message);
    let html = `<div class="card" style="background:var(--success-dim);border-color:rgba(34,197,94,0.3);">
      <div class="fw-600 mb-8">✅ Import Complete</div>
      <p class="text-muted">${res.success_count} certificate(s) successfully imported.</p>
    </div>`;
    if (res.errors && res.errors.length) {
      html += `<div class="card mt-12" style="background:var(--warning-dim);border-color:rgba(245,158,11,0.3);">
        <div class="fw-600 mb-8">⚠️ ${res.errors.length} row(s) had errors:</div>
        ${res.errors.map(e=>`<p class="text-sm text-muted">• ${escHtml(e)}</p>`).join('')}
      </div>`;
    }
    resultsEl.innerHTML = html;
    toast('success',`${res.success_count} certificates imported!`);
  } catch(e) {
    resultsEl.innerHTML = `<div class="card" style="background:var(--danger-dim);border-color:rgba(239,68,68,0.3);"><p class="text-muted">❌ ${escHtml(e.message)}</p></div>`;
    toast('error', e.message);
  }
}

function downloadSampleCSV() {
  const rows = [
    ['student_name','student_email','student_phone','degree_type','course','graduation_year','issue_date','template'],
    ['Rahul Sharma','rahul@example.com','9876543210','B.Tech','Computer Science Engineering','2026','2026-06-01','modern'],
    ['Priya Patel','priya@example.com','9812345678','MBA','Business Administration','2026','2026-06-01','royal'],
    ['Ankit Verma','ankit@example.com','','M.Tech','Artificial Intelligence','2026','2026-06-01','classic'],
  ];
  const csv = rows.map(r => r.map(c => `"${c}"`).join(',')).join('\n');
  const blob = new Blob([csv], {type:'text/csv'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob);
  a.download = 'sample_certificates.csv'; a.click();
}

/* College: Change Password */
function renderColPassword(el) {
  el.innerHTML = `
    <div class="page-header"><div class="page-title">Change Password</div><div class="page-subtitle">Update your college account password</div></div>
    <div class="card" style="max-width:420px;">
      <div class="form-group"><label class="form-label">Current Password <span class="req">*</span></label><input class="form-control" id="cp-current" type="password" placeholder="Enter current password"></div>
      <div class="form-group"><label class="form-label">New Password <span class="req">*</span></label><input class="form-control" id="cp-new" type="password" placeholder="Min 8 characters" oninput="updatePwdStrength(this.value)">
        <div class="pwd-strength mt-4"><div class="pwd-strength-fill" id="pwd-fill" style="width:0%;background:var(--danger)"></div></div>
        <div class="text-xs text-muted mt-4" id="pwd-hint">Enter a password</div>
      </div>
      <div class="form-group"><label class="form-label">Confirm New Password <span class="req">*</span></label><input class="form-control" id="cp-confirm" type="password" placeholder="Repeat new password"></div>
      <button class="btn btn-primary btn-full" onclick="submitChangePassword()">🔑 Update Password</button>
    </div>`;
}

function updatePwdStrength(v) {
  let score = 0;
  if (v.length >= 8) score++;
  if (/[A-Z]/.test(v)) score++;
  if (/[0-9]/.test(v)) score++;
  if (/[^A-Za-z0-9]/.test(v)) score++;
  const fill = document.getElementById('pwd-fill');
  const hint = document.getElementById('pwd-hint');
  const map = [[25,'var(--danger)','Weak'],[50,'var(--warning)','Fair'],[75,'var(--info)','Good'],[100,'var(--success)','Strong']];
  const [w,col,label] = map[Math.max(0,score-1)] || map[0];
  fill.style.width = w+'%'; fill.style.background = col;
  hint.textContent = label;
}

async function submitChangePassword() {
  const current = val('cp-current'), np = val('cp-new'), conf = val('cp-confirm');
  if (!current || !np || !conf) return toast('error','All fields required.');
  if (np !== conf) return toast('error','Passwords do not match.');
  if (np.length < 8) return toast('error','Minimum 8 characters.');
  try {
    const res = await api('POST','api/change_password',{current_password:current, new_password:np});
    if (!res.success) throw new Error(res.message);
    toast('success','Password changed successfully!');
    document.getElementById('cp-current').value = '';
    document.getElementById('cp-new').value = '';
    document.getElementById('cp-confirm').value = '';
  } catch(e) { toast('error', e.message); }
}

/* ====================================================
   AUTH TABS
   ==================================================== */
function switchAuthTab(tab) {
  document.querySelectorAll('.auth-tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.login-form').forEach(f => f.classList.add('hidden'));
  document.querySelector(`.auth-tab[data-tab="${tab}"]`).classList.add('active');
  document.getElementById(`form-${tab}`).classList.remove('hidden');
}

/* ====================================================
   LOGIN HANDLERS
   ==================================================== */
async function loginSuperAdmin() {
  const username = val('sa-username'), password = val('sa-password');
  if (!username || !password) return toast('error','Enter username and password.');
  try {
    const res = await api('POST','api/super_admin_login',{username, password});
    if (!res.success) throw new Error(res.message);
    App.role = 'super_admin';
    App.user = {username: res.username};
    toast('success','Welcome back, Super Admin!');
    const colRes = await api('GET','api/get_colleges');
    App.colleges = colRes.colleges || [];
    showDashboard('super_admin');
  } catch(e) { toast('error', e.message); }
}

async function loginCollege() {
  const username = val('col-username'), password = val('col-password');
  if (!username || !password) return toast('error','Enter username and password.');
  try {
    const res = await api('POST','api/college_login',{username, password});
    if (!res.success) throw new Error(res.message);
    App.role = 'college';
    App.user = {college_id: res.college_id, college_name: res.college_name};
    toast('success',`Welcome, ${res.college_name}!`);
    showDashboard('college');
  } catch(e) { toast('error', e.message); }
}

async function loginStudent() {
  const student_id = val('stu-id').toUpperCase().trim();
  if (!student_id) return toast('error','Enter your Student ID.');
  try {
    const res = await api('POST','api/student_login',{student_id});
    if (!res.success) throw new Error(res.message);
    toast('success','Welcome! Loading your certificate…');
    showStudentView(res.certificate);
  } catch(e) { toast('error', e.message); }
}

/* ====================================================
   STUDENT VIEW
   ==================================================== */
function renderStudentCertificate(cert) {
  const infoEl = document.getElementById('student-cert-info');
  const iframeEl = document.getElementById('cert-iframe');
  if (infoEl) {
    infoEl.innerHTML = `
      <div style="font-family:'Syne',sans-serif;font-weight:700;font-size:18px;color:var(--text);">${escHtml(cert.student_name)}</div>
      <div class="text-muted text-sm mt-4">${escHtml(cert.degree_type)} · ${escHtml(cert.course)} · ${cert.graduation_year}</div>
      <div class="text-muted text-sm mt-4">${escHtml(cert.college_name)}</div>`;
  }
  if (iframeEl) {
    // Use certificate_id for public render (no session restriction)
    const url = `api/render_certificate?cert_id=${encodeURIComponent(cert.certificate_id)}&t=${Date.now()}`;
    iframeEl.src = url;
    iframeEl.onload = function() {
      // Ensure iframe is visible
      iframeEl.style.opacity = '1';
    };
  }
}

function printCertificate() {
  const iframe = document.getElementById('cert-iframe');
  if (iframe && iframe.contentWindow) {
    iframe.contentWindow.print();
  } else {
    window.open(`api/render_certificate?cert_id=${encodeURIComponent(App.user.certificate?.certificate_id)}&print=1`,'_blank');
  }
}

function shareCertificate() {
  const cert = App.user.certificate;
  if (!cert) return;
  const url = `${window.location.origin}${window.location.pathname}?page=verify&cert_id=${cert.certificate_id}`;
  if (navigator.share) {
    navigator.share({ title: 'My Graduation Certificate', url });
  } else {
    navigator.clipboard.writeText(url).then(() => toast('success','Verification link copied to clipboard!'));
  }
}

/* ====================================================
   PUBLIC VERIFICATION
   ==================================================== */
async function verifyCertificate(certId) {
  certId = (certId || val('verify-input') || '').toUpperCase().trim();
  if (!certId) return toast('error','Enter a Certificate ID.');
  const resultEl = document.getElementById('verify-result');
  resultEl.innerHTML = loadingHTML('Verifying…');
  resultEl.classList.remove('hidden');
  try {
    const res = await fetch(`api/verify?cert_id=${encodeURIComponent(certId)}`,{credentials:'same-origin'});
    const data = await res.json();
    if (data.success && data.status === 'VALID') {
      const c = data.certificate;
      const bc = data.blockchain;
      resultEl.className = 'verify-result valid';
      resultEl.innerHTML = `
        <div class="verify-status-badge">
          <div class="verify-status-icon">✅</div>
          <div class="verify-status-text">
            <h3>VALID CERTIFICATE</h3>
            <p>This certificate is authentic and verified by EduVerify 2.0</p>
          </div>
        </div>
        <div class="section-divider"></div>
        <div class="cert-detail-grid">
          <div class="cert-detail-item"><div class="cert-detail-label">Student Name</div><div class="cert-detail-value">${escHtml(c.student_name)}</div></div>
          <div class="cert-detail-item"><div class="cert-detail-label">Degree</div><div class="cert-detail-value">${escHtml(c.degree_type)}</div></div>
          <div class="cert-detail-item"><div class="cert-detail-label">Course</div><div class="cert-detail-value">${escHtml(c.course)}</div></div>
          <div class="cert-detail-item"><div class="cert-detail-label">Graduation Year</div><div class="cert-detail-value">${escHtml(String(c.graduation_year))}</div></div>
          <div class="cert-detail-item"><div class="cert-detail-label">Issue Date</div><div class="cert-detail-value">${escHtml(c.issue_date)}</div></div>
          <div class="cert-detail-item"><div class="cert-detail-label">Issued By</div><div class="cert-detail-value">${escHtml(c.college_name)}</div></div>
          <div class="cert-detail-item" style="grid-column:1/-1"><div class="cert-detail-label">Certificate ID</div><div class="cert-detail-value td-mono">${escHtml(c.certificate_id)}</div></div>
        </div>
        ${bc && (bc.hash || bc.status) ? `
          <div style="background:var(--surface);border:1px solid ${bc.on_chain_verified ? 'rgba(34,197,94,0.3)' : 'var(--border)'};border-radius:10px;padding:12px 16px;margin-top:16px;">
            <div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:13px;color:${bc.on_chain_verified ? 'var(--success)' : 'var(--text-2)'};">
              <span>${bc.on_chain_verified ? '⛓️ Verified on Ethereum Blockchain' : (bc.status === 'confirmed' ? '⛓️ Blockchain Verified' : '🔒 Cryptographic SHA-256 Fingerprint')}</span>
            </div>
            ${bc.hash ? `<div class="text-xs text-muted mt-4" style="word-break:break-all;font-family:monospace;">Hash: ${escHtml(bc.hash)}</div>` : ''}
            ${bc.tx_hash ? `<div class="text-xs text-muted mt-2" style="word-break:break-all;font-family:monospace;">Tx: ${escHtml(bc.tx_hash)}</div>` : ''}
          </div>` : ''}`;
    } else {
      resultEl.className = 'verify-result invalid';
      resultEl.innerHTML = `
        <div class="verify-status-badge">
          <div class="verify-status-icon">❌</div>
          <div class="verify-status-text">
            <h3>INVALID CERTIFICATE</h3>
            <p>No certificate found for ID: <strong>${escHtml(certId)}</strong></p>
          </div>
        </div>
        <p class="text-muted text-sm mt-12">If you believe this is an error, please contact the issuing college or EduVerify support.</p>`;
    }
  } catch(e) {
    resultEl.className = 'verify-result invalid';
    resultEl.innerHTML = `<p class="text-muted">Verification failed: ${escHtml(e.message)}</p>`;
  }
}

/* QR Scanner */
function startQRScanner() {
  const scannerSection = document.getElementById('qr-scanner-section');
  const blockedSection = document.getElementById('qr-camera-blocked');
  const startBtn       = document.getElementById('qr-start-btn');

  scannerSection.classList.add('hidden');
  if (blockedSection) blockedSection.classList.add('hidden');

  if (!window.Html5Qrcode) {
    toast('error', 'QR scanner library not loaded. Check internet connection.');
    return;
  }

  // Check if camera is available
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    // Camera blocked - show Chrome flag instructions
    if (blockedSection) blockedSection.classList.remove('hidden');
    if (startBtn) startBtn.classList.add('hidden');
    return;
  }

  // Test camera permission first
  navigator.mediaDevices.getUserMedia({ video: true })
    .then(stream => {
      // Stop test stream
      stream.getTracks().forEach(t => t.stop());

      // Now start QR scanner
      scannerSection.classList.remove('hidden');
      if (startBtn) startBtn.classList.add('hidden');

      App.qrScanner = new Html5Qrcode('qr-reader');
      App.qrScanner.start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: { width: 250, height: 250 } },
        (decodedText) => {
          stopQRScanner();
          let certId = decodedText;
          const match = decodedText.match(/cert_id=([^&]+)/i);
          if (match) certId = decodeURIComponent(match[1]);
          certId = certId.toUpperCase().trim();
          document.getElementById('verify-input').value = certId;
          document.getElementById('verify-cert-section').classList.remove('hidden');
          toast('success', 'QR Code scanned! Verifying…');
          verifyCertificate(certId);
        },
        () => {} // ignore frame errors
      ).catch(e => {
        stopQRScanner();
        if (blockedSection) blockedSection.classList.remove('hidden');
        if (startBtn) startBtn.classList.add('hidden');
      });
    })
    .catch(err => {
      // Camera permission denied or not available
      if (blockedSection) blockedSection.classList.remove('hidden');
      if (startBtn) startBtn.classList.add('hidden');
    });
}

function retryQRScanner() {
  const blockedSection = document.getElementById('qr-camera-blocked');
  const startBtn       = document.getElementById('qr-start-btn');
  if (blockedSection) blockedSection.classList.add('hidden');
  if (startBtn) startBtn.classList.remove('hidden');
  startQRScanner();
}

function stopQRScanner() {
  if (App.qrScanner) {
    try { App.qrScanner.stop(); } catch(e) {}
    App.qrScanner = null;
  }
  const qrSection = document.getElementById('qr-scanner-section');
  if (qrSection) qrSection.classList.add('hidden');
  const startBtn = document.getElementById('qr-start-btn');
  if (startBtn) startBtn.classList.remove('hidden');
  const certSection = document.getElementById('verify-cert-section');
  if (certSection) certSection.classList.remove('hidden');
}


/* ====================================================
   BULK SELECTION & EMAIL
   ==================================================== */
function toggleSelectAll(checked) {
  window._selectedCertIds = window._selectedCertIds || new Set();
  const checkboxes = document.querySelectorAll('.cert-checkbox');
  checkboxes.forEach(chk => {
    chk.checked = checked;
    const id = parseInt(chk.dataset.id);
    if (checked) {
      window._selectedCertIds.add(id);
      const row = document.getElementById(`cert-row-${id}`);
      if (row) row.style.background = 'var(--accent-dim)';
    } else {
      window._selectedCertIds.delete(id);
      const row = document.getElementById(`cert-row-${id}`);
      if (row) row.style.background = '';
    }
  });
  updateBulkActionBar();
}

function toggleCertSelection(id, checked) {
  window._selectedCertIds = window._selectedCertIds || new Set();
  if (checked) {
    window._selectedCertIds.add(id);
    const row = document.getElementById(`cert-row-${id}`);
    if (row) row.style.background = 'var(--accent-dim)';
  } else {
    window._selectedCertIds.delete(id);
    const row = document.getElementById(`cert-row-${id}`);
    if (row) row.style.background = '';
    // Uncheck select-all if any unchecked
    const selectAll = document.getElementById('select-all-chk');
    if (selectAll) selectAll.checked = false;
  }
  updateBulkActionBar();
}

function updateBulkActionBar() {
  const bar      = document.getElementById('bulk-action-bar');
  const countEl  = document.getElementById('selected-count');
  const count    = window._selectedCertIds ? window._selectedCertIds.size : 0;
  if (!bar) return;
  if (count > 0) {
    bar.style.display = 'flex';
    if (countEl) countEl.textContent = count;
    // Check if all selected
    const allChk = document.querySelectorAll('.cert-checkbox');
    const selectAll = document.getElementById('select-all-chk');
    if (selectAll) selectAll.checked = (count === allChk.length);
  } else {
    bar.style.display = 'none';
  }
}

function clearAllSelections() {
  window._selectedCertIds = new Set();
  document.querySelectorAll('.cert-checkbox').forEach(chk => {
    chk.checked = false;
    const id = parseInt(chk.dataset.id);
    const row = document.getElementById(`cert-row-${id}`);
    if (row) row.style.background = '';
  });
  const selectAll = document.getElementById('select-all-chk');
  if (selectAll) selectAll.checked = false;
  updateBulkActionBar();
}

async function sendBulkEmail() {
  const ids = window._selectedCertIds ? [...window._selectedCertIds] : [];
  if (!ids.length) return toast('error', 'No students selected.');

  const count = ids.length;
  if (!confirm(`Send certificate email to ${count} student(s)?`)) return;

  // Show progress modal
  openModal('modal-bulk-email', `
    <div class="modal-header">
      <div class="modal-title">📧 Sending Bulk Emails</div>
    </div>
    <div class="modal-body" style="text-align:center;padding:40px;">
      <div class="spinner spinner-lg" style="margin:0 auto 20px;"></div>
      <div class="fw-600" style="font-size:16px;">Sending emails to ${count} student(s)…</div>
      <div class="text-muted text-sm mt-8">Please wait, do not close this window.</div>
    </div>`);

  try {
    const res = await api('POST', 'api/send_bulk_email', { cert_ids: ids });

    closeModal('modal-bulk-email');

    // Show results modal
    const hasErrors = res.errors && res.errors.length > 0;
    openModal('modal-bulk-result', `
      <div class="modal-header">
        <div class="modal-title">📧 Bulk Email Results</div>
        <button class="modal-close" onclick="closeModal('modal-bulk-result')">✕</button>
      </div>
      <div class="modal-body">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:20px;">
          <div class="card" style="background:var(--success-dim);border-color:rgba(34,197,94,0.3);text-align:center;">
            <div style="font-size:36px;font-weight:800;color:var(--success);">${res.sent || 0}</div>
            <div class="text-muted text-sm">Sent Successfully</div>
          </div>
          <div class="card" style="background:var(--danger-dim);border-color:rgba(239,68,68,0.3);text-align:center;">
            <div style="font-size:36px;font-weight:800;color:var(--danger);">${res.failed || 0}</div>
            <div class="text-muted text-sm">Failed</div>
          </div>
        </div>
        ${hasErrors ? `
          <div class="card" style="background:var(--warning-dim);border-color:rgba(245,158,11,0.3);">
            <div class="fw-600 mb-8">⚠️ Failed emails:</div>
            ${res.errors.map(e => `<p class="text-sm text-muted" style="margin:4px 0;">• ${escHtml(e)}</p>`).join('')}
          </div>` : ''}
      </div>
      <div class="modal-footer">
        <button class="btn btn-primary" onclick="closeModal('modal-bulk-result');clearAllSelections();">Done</button>
      </div>`);

    if (res.sent > 0) toast('success', `${res.sent} email(s) sent successfully!`);
    if (res.failed > 0) toast('error', `${res.failed} email(s) failed.`);

  } catch(e) {
    closeModal('modal-bulk-email');
    toast('error', 'Bulk email failed: ' + e.message);
  }
}

/* ====================================================
   LOGOUT
   ==================================================== */
async function logout() {
  await api('GET','api/logout');
  App.role = null; App.user = {}; App.certs = []; App.colleges = [];
  toast('info','Logged out.');
  showLanding();
}

/* ====================================================
   MODAL HELPERS
   ==================================================== */
function openModal(id, html, extraClass = '') {
  let overlay = document.getElementById(id);
  if (!overlay) {
    overlay = document.createElement('div');
    overlay.id = id;
    overlay.className = `modal-overlay${extraClass?' '+extraClass:''}`;
    overlay.innerHTML = `<div class="modal ${extraClass}">${html}</div>`;
    overlay.addEventListener('click', e => { if (e.target === overlay) closeModal(id); });
    document.body.appendChild(overlay);
  } else {
    overlay.querySelector('.modal').innerHTML = html;
  }
  overlay.classList.add('open');
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove('open');
}

/* ====================================================
   TOAST
   ==================================================== */
function toast(type, message, title) {
  const container = document.getElementById('toast-container');
  if (!container) return;
  const titles = { success:'Success', error:'Error', info:'Info', warning:'Warning' };
  const t = document.createElement('div');
  t.className = `toast toast-${type}`;
  t.innerHTML = `<div class="toast-icon"></div><div class="toast-body"><div class="toast-title">${escHtml(title||titles[type]||type)}</div><div class="toast-msg">${escHtml(message)}</div></div><button class="toast-close" onclick="this.parentElement.remove()">✕</button>`;
  container.appendChild(t);
  setTimeout(() => { t.classList.add('hide'); setTimeout(() => t.remove(), 300); }, 4000);
}

/* ====================================================
   GLOBAL EVENTS
   ==================================================== */
function bindGlobalEvents() {
  // Enter key on login forms
  document.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      const active = document.querySelector('.auth-screen.active');
      if (!active) return;
      const tab = document.querySelector('.auth-tab.active');
      if (!tab) return;
      const t = tab.dataset.tab;
      if (t === 'superadmin') loginSuperAdmin();
      else if (t === 'college') loginCollege();
      else if (t === 'student') loginStudent();
    }
  });
}

/* Mobile sidebar */
function toggleSidebarMobile() {
  document.getElementById('sidebar').classList.toggle('open');
  document.getElementById('sidebar-overlay').classList.toggle('open');
}
function closeSidebarMobile() {
  document.getElementById('sidebar').classList.remove('open');
  document.getElementById('sidebar-overlay').classList.remove('open');
}

/* ====================================================
   UTILITIES
   ==================================================== */
function val(id) { const el = document.getElementById(id); return el ? el.value.trim() : ''; }
function escHtml(s) {
  if (s === null || s === undefined) return '';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}
function loadingHTML(msg='Loading…') {
  return `<div class="flex-center" style="padding:60px;gap:16px;flex-direction:column;"><div class="spinner spinner-lg"></div><p class="text-muted">${msg}</p></div>`;
}
function emptyStateHTML(icon, title, text) {
  return `<div class="empty-state"><div class="empty-state-icon">${icon}</div><h3>${title}</h3><p>${text}</p></div>`;
}
function errorHTML(msg) {
  return `<div class="card" style="background:var(--danger-dim);border-color:rgba(239,68,68,0.3);max-width:480px;margin:40px auto;"><p class="fw-600" style="color:var(--danger);">❌ Error</p><p class="text-muted mt-8">${escHtml(msg)}</p></div>`;
}
