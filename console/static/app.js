'use strict';

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const state = { csrf: '', token: localStorage.getItem('ctgpanel_token') || '', tab: 'overview', path: '/www/wwwroot/ctg', timer: null, loginStage: 'password' };

const enc = encodeURIComponent;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtSize = n => {
  if (n == null) return '-';
  const u = ['B', 'KB', 'MB', 'GB', 'TB'];
  let i = 0, v = Number(n);
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  return `${v.toFixed(i ? 1 : 0)} ${u[i]}`;
};
const fmtTime = ts => {
  if (!ts) return '-';
  if (typeof ts === 'string') return ts;
  const d = new Date(ts * 1000);
  return d.toLocaleString('zh-CN', { hour12: false });
};
const pill = (text, cls) => `<span class="pill ${cls || ''}">${esc(text)}</span>`;

// ------------------------------------------------------------ 请求

async function api(path, opts = {}) {
  const init = { method: opts.method || 'GET', credentials: 'same-origin', headers: {} };
  if (opts.body !== undefined) {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(opts.body);
  }
  if (state.csrf) init.headers['X-CSRF'] = state.csrf;
  if (state.token) init.headers['X-Panel-Token'] = state.token;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 30000);
  let resp;
  try {
    resp = await fetch(path.replace(/^\//, ''), { ...init, signal: ctrl.signal });
  } catch (e) {
    throw new Error(e && e.name === 'AbortError' ? '请求超时（30 秒），请重试' : '网络错误：无法连接面板接口');
  } finally {
    clearTimeout(timer);
  }
  const ct = resp.headers.get('content-type') || '';
  const data = ct.includes('application/json') ? await resp.json() : await resp.text();
  if (!resp.ok) {
    if (resp.status === 401 && !path.includes('/api/login')) {
      state.token = '';
      localStorage.removeItem('ctgpanel_token');
      showLogin();
    }
    let msg = '请求失败';
    if (typeof data === 'string') msg = data;
    else if (data && data.detail) msg = typeof data.detail === 'string' ? data.detail : (data.detail.msg || JSON.stringify(data.detail));
    throw new Error(msg);
  }
  return data;
}

let toastTimer = null;
function toast(msg, kind = '') {
  const el = $('#toast');
  el.textContent = msg;
  el.className = 'toast ' + kind;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add('hidden'), 3200);
}

// ------------------------------------------------------------ 模态框

let modalHandler = null;
function showModal(title, html, okText, handler) {
  $('#modal-title').textContent = title;
  $('#modal-body').innerHTML = html;
  $('#modal-ok').textContent = okText || '确定';
  $('#modal').classList.remove('hidden');
  modalHandler = handler || null;
}
function closeModal() {
  $('#modal').classList.add('hidden');
  $('#modal-body').innerHTML = '';
  modalHandler = null;
}
$('#modal-ok').addEventListener('click', async () => {
  if (!modalHandler) return closeModal();
  $('#modal-ok').disabled = true;
  try {
    const keep = await modalHandler();
    if (keep !== false) closeModal();
  } catch (e) { toast(e.message, 'bad'); }
  finally { $('#modal-ok').disabled = false; }
});
$('#modal-cancel').addEventListener('click', closeModal);

// ------------------------------------------------------------ 登录

function showLogin() {
  state.csrf = '';
  $('#app').classList.add('hidden');
  $('#setup').classList.add('hidden');
  $('#login').classList.remove('hidden');
  $('#step-password').classList.remove('hidden');
  $('#step-code').classList.add('hidden');
  $('#login-msg').textContent = '';
  state.loginStage = 'password';
  setTimeout(() => $('#pw').focus(), 100);
}

$('#login-form').addEventListener('submit', async e => {
  e.preventDefault();
  const msg = $('#login-msg');
  msg.textContent = '';
  try {
    if (state.loginStage === 'password') {
      const password = $('#pw').value;
      if (!password) return;
      const r = await api('/api/login', { method: 'POST', body: { password } });
      if (r.setup) { $('#login').classList.add('hidden'); startSetup(r.token); return; }
      state.loginStage = 'code';
      $('#step-password').classList.add('hidden');
      $('#step-code').classList.remove('hidden');
      setTimeout(() => $('#code').focus(), 100);
    } else {
      const code = $('#code').value.trim();
      if (!code) return;
      const r = await api('/api/login/2fa', { method: 'POST', body: { code } });
      state.csrf = r.csrf;
      if (r.token) { state.token = r.token; localStorage.setItem('ctgpanel_token', r.token); }
      await boot();
    }
  } catch (err) { msg.textContent = err.message; }
});

$('#back-pw').addEventListener('click', () => {
  state.loginStage = 'password';
  $('#step-code').classList.add('hidden');
  $('#step-password').classList.remove('hidden');
  $('#login-msg').textContent = '';
});

function startSetup(token) {
  $('#setup').classList.remove('hidden');
  $('#recovery-box').classList.add('hidden');
  $('#setup-code').value = '';
  $('#setup-msg').textContent = '';
  $('#qr').classList.remove('hidden');
  $('#qr').src = 'api/setup/qr?token=' + enc(token);
  $('#manual-key').open = false;
  $('#otp-secret').textContent = '获取中…';
  state.setupToken = token;
  state.otpSecret = '';
  api('/api/setup/info?token=' + enc(token)).then(info => {
    state.otpSecret = info.secret;
    $('#otp-secret').textContent = info.grouped;
    $('#otp-account').textContent = info.account;
    $('#otp-issuer').textContent = info.issuer;
  }).catch(() => { $('#otp-secret').textContent = '密钥获取失败，请重新登录'; });
}

$('#copy-secret').addEventListener('click', async () => {
  const text = state.otpSecret || $('#otp-secret').textContent.replace(/\s+/g, '');
  if (!text || text.includes('获取')) return;
  try {
    await navigator.clipboard.writeText(text);
    toast('密钥已复制');
  } catch (e) {
    window.prompt('请手动复制密钥：', text);
  }
});

$('#setup-confirm').addEventListener('click', async () => {
  const msg = $('#setup-msg');
  msg.textContent = '';
  try {
    const r = await api('/api/setup/confirm', { method: 'POST', body: { token: state.setupToken, code: $('#setup-code').value.trim() } });
    state.csrf = r.csrf;
    if (r.token) { state.token = r.token; localStorage.setItem('ctgpanel_token', r.token); }
    $('#recovery-list').textContent = r.recovery.join('\n');
    $('#recovery-box').classList.remove('hidden');
    $('#qr').classList.add('hidden');
  } catch (e) { msg.textContent = e.message; }
});

$('#recovery-done').addEventListener('click', async () => { await boot(); });

$('#logout').addEventListener('click', async () => {
  try { await api('/api/logout', { method: 'POST' }); } catch (e) {}
  state.token = '';
  localStorage.removeItem('ctgpanel_token');
  showLogin();
});

// ------------------------------------------------------------ 启动

// 小屏下表格统一放进横向滚动容器，避免挤压变形
function wrapTables(scope) {
  (scope || document).querySelectorAll('table').forEach(t => {
    if (t.parentElement && t.parentElement.classList.contains('table-wrap')) return;
    const box = document.createElement('div');
    box.className = 'table-wrap';
    t.parentNode.insertBefore(box, t);
    box.appendChild(t);
  });
}

async function boot() {
  const me = await api('/api/me');
  state.csrf = me.csrf;
  $('#login').classList.add('hidden');
  $('#setup').classList.add('hidden');
  $('#app').classList.remove('hidden');
  if (!state.tableObserver) {
    state.tableObserver = new MutationObserver(() => wrapTables($('#view')));
    state.tableObserver.observe($('#view'), { childList: true, subtree: true });
  }
  wrapTables($('#view'));
  if (me.initial_password) setTimeout(() => toast('仍在使用初始密码，请到「安全」页修改', 'bad'), 600);
  switchTab(state.tab);
}

function switchTab(tab) {
  state.tab = tab;
  $$('#tabs button').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  if (state.timer) { clearInterval(state.timer); state.timer = null; }
  const view = $('#view');
  view.innerHTML = '<p class="muted">加载中…</p>';
  const render = {
    overview: renderOverview, deploy: renderDeploy, services: renderServices,
    files: () => renderFiles(state.path), config: renderConfig,
    logs: renderLogs, db: renderDB, security: renderSecurity, ltda: renderLtda, titles: renderTitles, update: renderUpdate,
  }[tab];
  if (!render) { view.innerHTML = '<div class="card"><b>页面模块加载失败</b><p class="muted">请刷新页面重试</p></div>'; return; }
  render().catch(e => { view.innerHTML = `<div class="card"><b>加载失败</b><p class="muted">${esc(e.message)}</p></div>`; });
}

$('#tabs').addEventListener('click', e => {
  const btn = e.target.closest('button[data-tab]');
  if (btn) switchTab(btn.dataset.tab);
});

// ------------------------------------------------------------ 概览

let clockTimer = null;
function startClock() {
  if (clockTimer) return;
  const tick = () => { $('#clock').textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false }); };
  tick();
  clockTimer = setInterval(tick, 1000);
}

async function renderOverview() {
  startClock();
  const d = await api('/api/overview');
  const memPct = d.mem.total ? (1 - d.mem.available / d.mem.total) * 100 : 0;
  const diskPct = d.disk.total ? d.disk.used / d.disk.total * 100 : 0;
  const colorCard = (name) => {
    const c = d.colors[name];
    const active = d.active === name;
    return `<div class="color-card ${active ? 'active' : ''}">
      <div class="color-head"><span class="color-name">${name}</span>
        ${active ? pill('在线', 'on') : pill('待机', 'info')}</div>
      <div class="kv"><span class="muted">服务</span><b>${pill(c.service, c.service === 'active' ? 'on' : 'off')}</b></div>
      <div class="kv"><span class="muted">健康检查</span><b>${c.health ? pill('正常', 'on') : pill('异常', 'off')}</b></div>
      <div class="kv"><span class="muted">版本</span><b>${esc(c.version || '-')}</b></div>
    </div>`;
  };
  $('#view').innerHTML = `
    <div class="grid g3" style="margin-bottom:12px">
      <div class="card"><h2>在线颜色</h2>
        <div style="font-size:26px;font-weight:700;text-transform:uppercase">${esc(d.active)}</div>
        <div class="muted small">公网版本 ${esc(d.public.version || '-')}</div></div>
      <div class="card"><h2>公网状态</h2>
        <div style="font-size:26px;font-weight:700;color:${d.public.code === '200' ? 'var(--green)' : 'var(--red)'}">${esc(d.public.code || '超时')}</div>
        <div class="muted small">https://ctg.071572.xyz</div></div>
      <div class="card"><h2>Nginx</h2>
        <div style="font-size:26px;font-weight:700">${pill(d.nginx, d.nginx === 'active' ? 'on' : 'off')}</div>
        <div class="muted small">运行 ${(d.uptime / 3600).toFixed(1)} 小时</div></div>
    </div>
    <div class="grid g2" style="margin-bottom:12px">${colorCard('red')}${colorCard('green')}</div>
    <div class="grid g2">
      <div class="card"><h2>内存</h2>
        <div class="kv"><span class="muted">已用 / 总量</span><b>${fmtSize(d.mem.total - d.mem.available)} / ${fmtSize(d.mem.total)}</b></div>
        <div class="kv"><span class="muted">占用率</span><b>${memPct.toFixed(1)}%</b></div>
        <div class="kv"><span class="muted">负载 (1/5/15)</span><b>${d.load.map(x => x.toFixed(2)).join(' / ')}</b></div>
      </div>
      <div class="card"><h2>磁盘 /www</h2>
        <div class="kv"><span class="muted">已用 / 总量</span><b>${fmtSize(d.disk.used)} / ${fmtSize(d.disk.total)}</b></div>
        <div class="kv"><span class="muted">占用率</span><b>${diskPct.toFixed(1)}%</b></div>
        <div class="kv"><span class="muted">可用</span><b>${fmtSize(d.disk.free)}</b></div>
      </div>
    </div>`;
  const refresh = document.createElement('button');
  refresh.className = 'btn tiny ghost';
  refresh.textContent = '刷新';
  refresh.style.marginTop = '10px';
  refresh.addEventListener('click', () => switchTab('overview'));
  $('#view').appendChild(refresh);
}

// ------------------------------------------------------------ 发布

async function renderDeploy() {
  const d = await api('/api/deploy/status');
  const target = d.active === 'green' ? 'red' : 'green';
  const colorBox = name => {
    const c = d[name];
    const active = d.active === name;
    return `<div class="color-card ${active ? 'active' : ''}">
      <div class="color-head"><span class="color-name">${name}</span>${active ? pill('在线', 'on') : pill('待机', 'info')}</div>
      <div class="kv"><span class="muted">服务</span><b>${pill(c.service, c.service === 'active' ? 'on' : 'off')}</b></div>
      <div class="kv"><span class="muted">健康</span><b>${c.health ? pill('正常', 'on') : pill('异常', 'off')}</b></div>
      <div class="kv"><span class="muted">版本</span><b>${esc(c.version || '-')}</b></div>
      <div class="row" style="margin-top:10px">
        <button class="btn tiny" data-deploy="${name}" ${active ? 'disabled' : ''}>构建并上线到 ${name}</button>
      </div>
    </div>`;
  };
  $('#view').innerHTML = `
    <div class="card" style="margin-bottom:12px">
      <h2>一键红绿上线</h2>
      <p class="muted small">把当前源码构建到 <b>${target}</b>，健康检查 → 18080 预演 → 切换公网 → 验收；任一步失败自动回切，全程不断线。</p>
      <div class="row">
        <button class="btn primary" id="oneclick">一键上线（→ ${target}）</button>
        <button class="btn" data-action="preflight">预演自检</button>
        <button class="btn" data-action="verify">公网验收</button>
        <button class="btn" data-action="rollback">回滚到另一色</button>
        <button class="btn" data-action="status">状态</button>
        <button class="btn ghost" id="d-refresh">刷新数据</button>
      </div>
    </div>
    <div class="grid g2" style="margin-bottom:12px">${colorBox('red')}${colorBox('green')}</div>
    <div class="card">
      <h2>执行输出 <span class="muted small" id="job-meta"></span></h2>
      <pre class="term" id="job-out">（还没有任务）</pre>
    </div>`;

  $('#oneclick').addEventListener('click', () => {
    showModal('确认上线', `<p>将把 <b>/www/wwwroot/ctg</b> 当前源码构建到 <b>${target}</b> 并切换公网流量。</p>
      <p class="muted small">构建通常需要 1–3 分钟，期间旧版本继续服务，不会中断。</p>`, '开始', async () => {
      const r = await api('/api/deploy/run', { method: 'POST', body: { target } });
      watchJob(r.job);
    });
  });
  $$('[data-deploy]').forEach(b => b.addEventListener('click', () => {
    const color = b.dataset.deploy;
    showModal('确认发布', `<p>构建当前源码并上线到 <b>${color}</b>？</p>`, '开始', async () => {
      const r = await api('/api/deploy/run', { method: 'POST', body: { target: color } });
      watchJob(r.job);
    });
  }));
  $$('[data-action]').forEach(b => b.addEventListener('click', async () => {
    try {
      const r = await api('/api/deploy/action', { method: 'POST', body: { action: b.dataset.action } });
      watchJob(r.job);
    } catch (e) { toast(e.message, 'bad'); }
  }));
  $('#d-refresh').addEventListener('click', () => switchTab('deploy'));
}

async function watchJob(jid) {
  const out = $('#job-out');
  const meta = $('#job-meta');
  if (!out) return;
  out.textContent = '';
  while (true) {
    let j;
    try { j = await api('/api/job/' + jid); } catch (e) { toast(e.message, 'bad'); return; }
    out.textContent = j.output.join('\n') || '（无输出）';
    out.scrollTop = out.scrollHeight;
    if (meta) meta.textContent = `${j.name} · ${j.status === 'running' ? '运行中' : j.status} · ${j.started}`;
    if (j.status !== 'running') {
      toast(j.status === 'ok' ? '执行成功' : `执行结束：${j.status}`, j.status === 'ok' ? 'ok' : 'bad');
      if (meta) meta.textContent += ' · 点击「刷新数据」更新状态';
      return;
    }
    await sleep(1200);
  }
}


// ------------------------------------------------------------ 更新

async function renderUpdate() {
  const d = await api('/api/update/check');
  const status = d.has_update ? pill('有可用更新', 'info') : pill('已是最新', 'on');
  const notes = esc(d.notes || '该发行版没有填写更新说明').replace(/\n/g, '<br>');
  $('#view').innerHTML = `
    <div class="grid g3" style="margin-bottom:12px">
      <div class="card"><h2>当前版本</h2><div style="font-size:24px;font-weight:700">${esc(d.current)}</div>
        <div class="muted small">控制台 console</div></div>
      <div class="card"><h2>最新发行版</h2><div style="font-size:24px;font-weight:700">${esc(d.latest || '-')}</div>
        <div class="muted small">${esc(d.published_at || '')}</div></div>
      <div class="card"><h2>状态</h2><div style="font-size:20px;font-weight:600">${status}</div>
        <div class="muted small">来源 GitHub · skyunreal-ai/CTG-Soup</div></div>
    </div>
    <div class="card" style="margin-bottom:12px">
      <h2>${esc(d.name || '更新说明')}</h2>
      <div class="small" style="max-height:300px;overflow:auto;line-height:1.7">${notes}</div>
      <div class="row" style="margin-top:12px">
        <button class="btn" id="up-check">重新检查</button>
        <button class="btn primary" id="up-apply" ${d.has_update ? '' : 'disabled'}>更新到 ${esc(d.latest || '-')}</button>
        <a class="btn ghost" href="${esc(d.url)}" target="_blank" rel="noopener">打开发行版</a>
      </div>
      <p class="muted small">更新会下载发行版中的 console/ 目录，备份现有文件后重启面板；通常 10–30 秒。</p>
    </div>
    <div class="card">
      <h2>执行输出 <span class="muted small" id="job-meta"></span></h2>
      <pre class="term" id="job-out">（还没有任务）</pre>
    </div>`;
  $('#up-check').addEventListener('click', () => switchTab('update'));
  $('#up-apply').addEventListener('click', () => {
    showModal('确认更新控制台', `<p>将把控制台更新到 <b>${esc(d.latest)}</b>，并重启 ctg-panel。</p>
      <p class="muted small">现有 app.py 与 static 会先备份到 backups/。更新期间页面会短暂断开。</p>`, '开始更新', async () => {
      try {
        const r = await api('/api/update/apply', { method: 'POST', body: { tag: d.latest } });
        watchJob(r.job);
      } catch (e) { toast(e.message, 'bad'); }
    });
  });
}

// ------------------------------------------------------------ 服务

async function renderServices() {
  const d = await api('/api/services');
  const rows = d.items.map(s => `
    <tr>
      <td><b>${esc(s.unit)}</b><div class="muted small">${esc(s.label)}</div></td>
      <td>${pill(s.state, s.state === 'active' ? 'on' : (s.state === 'inactive' ? '' : 'warn'))}</td>
      <td class="muted small">${esc((s.since || '').slice(0, 19))}</td>
      <td class="actions">
        <button class="btn tiny" data-unit="${esc(s.unit)}" data-act="restart">重启</button>
        ${s.unit === 'nginx' ? `<button class="btn tiny" data-unit="nginx" data-act="reload">重载</button>` : ''}
        <button class="btn tiny ghost" data-unit="${esc(s.unit)}" data-act="${s.state === 'active' ? 'stop' : 'start'}">${s.state === 'active' ? '停止' : '启动'}</button>
      </td>
    </tr>`).join('');
  $('#view').innerHTML = `
    <div class="card">
      <h2>系统服务</h2>
      <p class="muted small">白名单内的服务可启停；Nginx 额外支持热重载配置。</p>
      <table><thead><tr><th>服务</th><th>状态</th><th>启动时间</th><th></th></tr></thead>
      <tbody>${rows}</tbody></table>
      <div class="row" style="margin-top:12px"><button class="btn" id="svc-refresh">刷新</button></div>
    </div>`;
  $('#svc-refresh').addEventListener('click', () => switchTab('services'));
  $$('[data-act]').forEach(b => b.addEventListener('click', async () => {
    const unit = b.dataset.unit, act = b.dataset.act;
    if (act === 'stop' && !confirm(`确定停止 ${unit}？`)) return;
    try {
      const r = await api('/api/service/action', { method: 'POST', body: { unit, action: act } });
      toast(`${unit} → ${r.state}`, 'ok');
      switchTab('services');
    } catch (e) { toast(e.message, 'bad'); }
  }));
}

// ------------------------------------------------------------ 文件

function crumbs(path) {
  const parts = path.split('/').filter(Boolean);
  let acc = '';
  const items = [`<button data-crumb="/">/</button>`];
  parts.forEach((p, i) => {
    acc += '/' + p;
    const target = acc;
    items.push(`<button data-crumb="${esc(target)}">${esc(p)}</button>${i < parts.length - 1 ? '<span>/</span>' : ''}`);
  });
  return items.join('');
}

async function renderFiles(path) {
  state.path = path || state.path;
  const d = await api('/api/files?path=' + enc(state.path));
  if (d.type === 'file') { return openEditor(state.path); }
  const rows = d.items.map(it => `
    <tr>
      <td class="name" data-name="${esc(it.name)}" data-dir="${it.dir}">
        <span class="file-icon">${it.dir ? '▸' : '·'}</span>${esc(it.name)}${it.link ? ' <span class="muted small">↗</span>' : ''}
      </td>
      <td class="muted small">${it.dir ? '目录' : fmtSize(it.size)}</td>
      <td class="muted small">${fmtTime(it.mtime)}</td>
    </tr>`).join('');
  $('#view').innerHTML = `
    <div class="card">
      <div class="row" style="justify-content:space-between;margin-bottom:8px">
        <div class="crumbs">${crumbs(state.path)}</div>
        <div class="row">
          <button class="btn tiny" id="f-mkdir">新建目录</button>
          <button class="btn tiny" id="f-upload">上传</button>
          <button class="btn tiny ghost" id="f-refresh">刷新</button>
        </div>
      </div>
      <input type="file" id="f-input" class="hidden">
      <table class="file-list"><thead><tr><th>名称</th><th>大小</th><th>修改时间</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="3" class="muted">空目录</td></tr>'}</tbody></table>
      <p class="muted small" style="margin-top:10px">可写范围：/www/wwwroot/ctg、/www/wwwroot/ctg-deploy、/www/server/panel/vhost/nginx；/www/wwwlogs 只读。</p>
    </div>`;

  $$('[data-crumb]').forEach(b => b.addEventListener('click', () => renderFiles(b.dataset.crumb)));
  $$('td.name').forEach(td => td.addEventListener('click', () => {
    const name = td.dataset.name;
    const full = state.path.replace(/\/$/, '') + '/' + name;
    if (td.dataset.dir === 'true') renderFiles(full);
    else openEditor(full);
  }));
  $('#f-refresh').addEventListener('click', () => renderFiles(state.path));
  $('#f-mkdir').addEventListener('click', () => {
    showModal('新建目录', `<label class="field">目录名<input type="text" id="mk-name" placeholder="例如 backups"></label>`, '创建', async () => {
      await api('/api/file/mkdir', { method: 'POST', body: { path: state.path, name: $('#mk-name').value.trim() } });
      toast('已创建', 'ok');
      setTimeout(() => renderFiles(state.path), 300);
    });
  });
  $('#f-upload').addEventListener('click', () => $('#f-input').click());
  $('#f-input').addEventListener('change', async e => {
    const file = e.target.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const resp = await fetch('api/file/upload?path=' + enc(state.path), { method: 'POST', headers: { 'X-CSRF': state.csrf }, body: fd });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || '上传失败');
      toast('上传成功', 'ok');
      renderFiles(state.path);
    } catch (err) { toast(err.message, 'bad'); }
    e.target.value = '';
  });
}

async function openEditor(path) {
  let d;
  try { d = await api('/api/file?path=' + enc(path)); }
  catch (e) {
    showModal('无法在线编辑', `<p class="muted">${esc(e.message)}</p><p><a href="api/file/download?path=${enc(path)}">下载该文件</a></p>`, '关闭', null);
    return;
  }
  showModal(path, `<textarea id="ed" spellcheck="false"></textarea>
    <div class="row" style="justify-content:space-between"><span class="muted small">${fmtSize(d.size)} · 保存时自动生成 .bak 备份</span>
    <button class="btn tiny danger" id="ed-del">删除文件</button></div>`, '保存', async () => {
    await api('/api/file/save', { method: 'POST', body: { path, content: $('#ed').value } });
    toast('已保存', 'ok');
  });
  $('#ed').value = d.content;
  $('#ed').style.minHeight = '46vh';
  $('#ed-del').addEventListener('click', () => {
    showModal('删除确认', `<p>将永久删除 <b class="mono">${esc(path)}</b>，请输入 <b>DELETE</b> 确认：</p>
      <input type="text" id="del-confirm" placeholder="DELETE">`, '删除', async () => {
      await api('/api/file/delete', { method: 'POST', body: { path, confirm: $('#del-confirm').value.trim() } });
      toast('已删除', 'ok');
      setTimeout(() => renderFiles(state.path), 300);
    });
  });
}

// ------------------------------------------------------------ 配置

async function renderConfig() {
  const [env, site] = await Promise.all([api('/api/env'), api('/api/nginx/site')]);
  $('#view').innerHTML = `
    <div class="card" style="margin-bottom:12px">
      <h2>后端环境变量 <span class="muted small">${esc(env.path)}</span></h2>
      <textarea id="env-ed" spellcheck="false" style="min-height:300px"></textarea>
      <div class="row" style="margin-top:10px">
        <button class="btn primary" id="env-save">保存 .env</button>
        <button class="btn tiny" data-svc="ctg-red-api">重启 Red</button>
        <button class="btn tiny" data-svc="ctg-green-api">重启 Green</button>
      </div>
      <p class="muted small">保存后需重启对应颜色服务才会生效；两个颜色共用这份 .env。</p>
    </div>
    <div class="card">
      <h2>站点 Nginx 配置 <span class="muted small">${esc(site.path)}</span></h2>
      <textarea id="site-ed" spellcheck="false" style="min-height:300px"></textarea>
      <div class="row" style="margin-top:10px">
        <button class="btn primary" id="site-save">保存配置</button>
        <button class="btn" id="nginx-test">测试并热重载</button>
      </div>
      <p class="muted small">注意：宝塔「反向代理」界面保存会覆盖 PROXY-CONF 段里的 include，改完请回来确认包含 <span class="mono">include /www/wwwroot/ctg-deploy/nginx/active.conf;</span>。</p>
    </div>`;
  $('#env-ed').value = env.content;
  $('#site-ed').value = site.content;

  $('#env-save').addEventListener('click', async () => {
    try {
      const r = await api('/api/env/save', { method: 'POST', body: { content: $('#env-ed').value } });
      toast(`已保存（备份 ${r.backup}）`, 'ok');
    } catch (e) { toast(e.message, 'bad'); }
  });
  $$('[data-svc]').forEach(b => b.addEventListener('click', async () => {
    try {
      await api('/api/service/action', { method: 'POST', body: { unit: b.dataset.svc, action: 'restart' } });
      toast('已重启 ' + b.dataset.svc, 'ok');
    } catch (e) { toast(e.message, 'bad'); }
  }));
  $('#site-save').addEventListener('click', async () => {
    try {
      const r = await api('/api/file/save', { method: 'POST', body: { path: site.path, content: $('#site-ed').value } });
      toast(`已保存（备份 ${r.backup}）`, 'ok');
    } catch (e) { toast(e.message, 'bad'); }
  });
  $('#nginx-test').addEventListener('click', async () => {
    try {
      await api('/api/service/action', { method: 'POST', body: { unit: 'nginx', action: 'reload' } });
      toast('配置已重载', 'ok');
    } catch (e) { toast(e.message, 'bad'); }
  });
}

// ------------------------------------------------------------ 日志

const LOG_LABELS = {
  nginx_error: 'Nginx 错误日志', nginx_access: '公网访问日志',
  red: 'Red API', green: 'Green API', panel: '面板自身',
};

async function renderLogs(source = 'nginx_error', lines = 150) {
  const d = await api(`/api/logs?source=${enc(source)}&lines=${lines}`);
  const opts = Object.keys(LOG_LABELS).map(k => `<option value="${k}" ${k === source ? 'selected' : ''}>${LOG_LABELS[k]}</option>`).join('');
  $('#view').innerHTML = `
    <div class="card">
      <div class="row" style="margin-bottom:10px">
        <select id="log-src" style="max-width:220px">${opts}</select>
        <select id="log-lines" style="max-width:120px">
          ${[100, 200, 500].map(n => `<option value="${n}" ${n === lines ? 'selected' : ''}>${n} 行</option>`).join('')}
        </select>
        <button class="btn tiny" id="log-refresh">刷新</button>
      </div>
      <pre class="term" id="log-body" style="max-height:60vh">${esc(d.content || '（空）')}</pre>
    </div>`;
  const reload = () => renderLogs($('#log-src').value, Number($('#log-lines').value));
  $('#log-src').addEventListener('change', reload);
  $('#log-lines').addEventListener('change', reload);
  $('#log-refresh').addEventListener('click', reload);
}

// ------------------------------------------------------------ 数据库

async function renderDB() {
  $('#view').innerHTML = `
    <div class="card">
      <h2>PostgreSQL 控制台</h2>
      <p class="muted small">库：ctg @ 127.0.0.1:5432。查询直接执行；写操作需在下方输入 RUN 确认。</p>
      <textarea id="sql" spellcheck="false" style="min-height:160px" placeholder="select count(*) from announcements;"></textarea>
      <div class="row" style="margin-top:10px">
        <input type="text" id="sql-confirm" placeholder="写操作需输入 RUN" style="max-width:220px">
        <button class="btn primary" id="sql-run">执行</button>
      </div>
      <pre class="term" id="sql-out" style="margin-top:12px;max-height:50vh">（结果）</pre>
    </div>`;
  $('#sql-run').addEventListener('click', async () => {
    const out = $('#sql-out');
    out.textContent = '执行中…';
    try {
      const r = await api('/api/db/query', { method: 'POST', body: { sql: $('#sql').value, confirm: $('#sql-confirm').value.trim() } });
      out.textContent = r.output || '（无输出，执行成功）';
    } catch (e) { out.textContent = '错误：' + e.message; }
  });
}

// ------------------------------------------------------------ 安全

async function renderSecurity() {
  const [info, aud] = await Promise.all([api('/api/security'), api('/api/audit?limit=80')]);
  const rows = aud.items.map(a => `<tr>
      <td class="muted small">${esc(a.ts)}</td>
      <td>${esc(a.action)}</td>
      <td class="muted small">${esc(a.detail)}</td>
      <td class="muted small">${esc(a.ip)}</td>
      <td>${a.ok ? pill('成功', 'on') : pill('失败', 'off')}</td>
    </tr>`).join('');
  $('#view').innerHTML = `
    <div class="grid g3" style="margin-bottom:12px">
      <div class="card"><h2>两步验证</h2><div style="font-size:20px;font-weight:600">${info.totp_bound ? '已绑定' : '未绑定'}</div>
        <div class="muted small">${esc(info.bound_at || '')}</div></div>
      <div class="card"><h2>恢复码</h2><div style="font-size:20px;font-weight:600">${info.recovery_left} 个</div>
        <div class="muted small">用完前请重新生成</div></div>
      <div class="card"><h2>密码</h2><div style="font-size:20px;font-weight:600">${info.initial_password ? '初始密码' : '已自定义'}</div>
        <div class="muted small">${esc(info.password_changed_at || '')}</div></div>
    </div>
    <div class="grid g2" style="margin-bottom:12px">
      <div class="card">
        <h2>修改密码</h2>
        <label class="field">原密码<input type="password" id="pw-old"></label>
        <label class="field">新密码（≥12 位）<input type="password" id="pw-new"></label>
        <label class="field">动态验证码<input type="text" id="pw-code" inputmode="numeric" maxlength="9"></label>
        <button class="btn primary block" id="pw-save">保存新密码</button>
      </div>
      <div class="card">
        <h2>验证器与恢复码</h2>
        <label class="field">密码<input type="password" id="sec-pw"></label>
        <label class="field">动态验证码<input type="text" id="sec-code" inputmode="numeric" maxlength="9"></label>
        <div class="row">
          <button class="btn" id="regen">重新生成恢复码</button>
          <button class="btn danger" id="reset-totp">重置两步验证</button>
        </div>
        <p class="muted small">重置后需重新扫码绑定；若手机丢失，也可 SSH 删除 data/totp.json。</p>
      </div>
    </div>
    <div class="card">
      <h2>最近操作审计</h2>
      <table><thead><tr><th>时间</th><th>动作</th><th>详情</th><th>IP</th><th>结果</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="5" class="muted">暂无记录</td></tr>'}</tbody></table>
    </div>`;

  $('#pw-save').addEventListener('click', async () => {
    try {
      await api('/api/security/password', { method: 'POST', body: {
        old: $('#pw-old').value, new: $('#pw-new').value, code: $('#pw-code').value.trim() } });
      toast('密码已更新', 'ok');
      switchTab('security');
    } catch (e) { toast(e.message, 'bad'); }
  });
  $('#regen').addEventListener('click', async () => {
    try {
      const r = await api('/api/security/recovery', { method: 'POST', body: {
        password: $('#sec-pw').value, code: $('#sec-code').value.trim() } });
      showModal('新的恢复码', `<p class="warn">只显示这一次，请立即保存：</p><pre class="recovery">${esc(r.recovery.join('\n'))}</pre>`, '已保存', null);
    } catch (e) { toast(e.message, 'bad'); }
  });
  $('#reset-totp').addEventListener('click', async () => {
    if (!confirm('确定重置两步验证？之后需要重新扫码绑定。')) return;
    try {
      const r = await api('/api/security/totp-reset', { method: 'POST', body: {
        password: $('#sec-pw').value, code: $('#sec-code').value.trim(), confirm: true } });
      toast(r.note, 'ok');
    } catch (e) { toast(e.message, 'bad'); }
  });
}

// ---------------------------------------------------------------- LTDA 镜像

async function renderLtda() {
  const view = $('#view');
  const ov = await api('/api/ltda/overview');
  const s = ov.settings || {};
  const st = ov.status || {};
  const c = ov.counts || {};
  view.innerHTML = `
    <div class="grid two">
      <div class="card">
        <h3>LTDA 镜像设置</h3>
        <p class="muted small">镜像小乌龟侦探社 soup-000 ~ soup-999，对应站点路径 /ltda/soup-xxx</p>
        <label class="check"><input type="checkbox" id="ltda-soup" ${s.soup_enabled !== false ? 'checked' : ''}> 开启 /ltda 页面映射</label>
        <label class="check"><input type="checkbox" id="ltda-rank" ${s.ranking_enabled ? 'checked' : ''}> 参与排行榜推荐</label>
        <p class="muted small">已同步 ${c.soup || 0} 篇汤 · ${c.competition || 0} 个比赛页 · 状态：${esc(st.state || 'idle')}${st.message ? '（' + esc(st.message) + '）' : ''}</p>
        <div class="row">
          <button class="btn primary" id="ltda-sync">增量同步</button>
          <button class="btn" id="ltda-full">全量同步</button>
          <button class="btn ghost" id="ltda-reload">刷新状态</button>
        </div>
        <p class="muted small" id="ltda-msg"></p>
      </div>
      <div class="card">
        <h3>比赛页发布</h3>
        <p class="muted small">上架后显示在站点 /competitions 的「LTDA 镜像比赛」</p>
        <div id="ltda-comps" class="muted small">加载中…</div>
      </div>
    </div>`;
  $('#ltda-soup').addEventListener('change', saveLtdaSettings);
  $('#ltda-rank').addEventListener('change', saveLtdaSettings);
  $('#ltda-reload').addEventListener('click', () => switchTab('ltda'));
  $('#ltda-sync').addEventListener('click', () => runLtdaSync(false));
  $('#ltda-full').addEventListener('click', () => runLtdaSync(true));
  loadLtdaComps();
}

async function saveLtdaSettings() {
  const msg = $('#ltda-msg');
  try {
    await api('/api/ltda/settings', { method: 'PUT', body: {
      soup_enabled: $('#ltda-soup').checked,
      ranking_enabled: $('#ltda-rank').checked,
    } });
    if (msg) msg.textContent = '设置已保存';
    toast('LTDA 设置已保存', 'ok');
  } catch (e) {
    if (msg) msg.textContent = e.message;
    toast(e.message, 'bad');
  }
}

async function runLtdaSync(full) {
  const msg = $('#ltda-msg');
  try {
    if (msg) msg.textContent = full ? '全量同步已触发，可能需要几分钟…' : '增量同步已触发…';
    const r = await api('/api/ltda/sync', { method: 'POST', body: { full } });
    if (msg) msg.textContent = r.message || '同步任务已启动';
    toast('同步任务已启动', 'ok');
  } catch (e) {
    if (msg) msg.textContent = e.message;
    toast(e.message, 'bad');
  }
}

async function loadLtdaComps() {
  const box = $('#ltda-comps');
  if (!box) return;
  try {
    const r = await api('/api/ltda/pages?section=competition');
    const items = r.items || [];
    if (!items.length) { box.textContent = '暂无比赛页'; return; }
    box.innerHTML = `<div class="table-wrap"><table><thead><tr><th>slug</th><th>标题</th><th>状态</th><th></th></tr></thead><tbody>${
      items.map((it) => `<tr><td class="mono">${esc(it.slug)}</td><td>${esc(it.title)}</td><td>${it.published ? '已上架' : '已下架'}</td><td><button class="btn tiny ${it.published ? 'ghost' : 'primary'}" data-slug="${esc(it.slug)}" data-pub="${it.published ? 0 : 1}">${it.published ? '下架' : '上架'}</button></td></tr>`).join('')
    }</tbody></table></div>`;
    box.querySelectorAll('button[data-slug]').forEach((btn) => btn.addEventListener('click', async () => {
      btn.disabled = true;
      try {
        await api('/api/ltda/publish', { method: 'POST', body: { slug: btn.dataset.slug, published: btn.dataset.pub === '1' } });
        toast('已更新', 'ok');
        loadLtdaComps();
      } catch (e) {
        toast(e.message, 'bad');
        btn.disabled = false;
      }
    }));
  } catch (e) {
    box.textContent = '加载失败：' + e.message;
  }
}

// ------------------------------------------------------------ 入口

window.addEventListener('error', (ev) => {
  const m = $('#login-msg');
  if (m && !m.textContent) m.textContent = '脚本错误：' + (ev.message || '未知错误');
});
window.addEventListener('unhandledrejection', (ev) => {
  const m = $('#login-msg');
  if (m && !m.textContent) m.textContent = '请求异常：' + ((ev.reason && ev.reason.message) || ev.reason || '未知错误');
});
(async () => {
  try { await boot(); }
  catch (e) { showLogin(); const m = $('#login-msg'); if (m) m.textContent = '启动失败：' + ((e && e.message) || e); }
})();// ---------------------------------------------------------------- 称号

async function renderTitles() {
  const view = $('#view');
  const data = await api('/api/titles');
  const items = data.catalog || [];
  const level = items.filter(i => i.kind === 'level');
  const ach = items.filter(i => i.kind === 'achievement');
  const hidden = items.filter(i => i.visibility !== 'public');
  const card = item => `
    <div class="card" style="padding:14px">
      <div class="row" style="justify-content:space-between;align-items:flex-start">
        <div><span style="font-size:20px">${esc(item.icon)}</span>
          <b style="margin-left:6px">${esc(item.name)}</b>
          ${item.visibility !== 'public' ? pill('隐藏', 'warn') : ''}
        </div>
        <span class="pill">${item.awarded_count || 0} 人</span>
      </div>
      <p class="muted small" style="margin:8px 0 2px">${esc(item.description || '')}</p>
      <p class="muted small">条件：${esc(item.condition || item.requirement || '-')} · ${esc(item.id)}</p>
    </div>`;
  view.innerHTML = `
    <div class="grid three">
      <div class="card"><h3>称号总数</h3><p style="font-size:28px;font-weight:800">${data.total || items.length}</p><p class="muted small">等级 ${level.length} · 成就 ${ach.length}</p></div>
      <div class="card"><h3>隐藏成就</h3><p style="font-size:28px;font-weight:800">${data.hidden || hidden.length}</p><p class="muted small">仅 Root / 控制台可见，普通用户不可见</p></div>
      <div class="card"><h3>累计发放</h3><p style="font-size:28px;font-weight:800">${data.awards || 0}</p><p class="muted small">含历史补发记录</p></div>
    </div>
    <div class="card"><h3>等级称号</h3><div class="grid three">${level.map(card).join('')}</div></div>
    <div class="card"><h3>成就称号</h3><p class="muted small">公开成就展示条件；隐藏成就不对普通用户展示，达成后才在其称号墙揭晓。</p><div class="grid three">${ach.map(card).join('')}</div></div>`;
}
