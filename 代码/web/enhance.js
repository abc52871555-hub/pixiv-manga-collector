/* ═══ ux ═══ */
{
/* 体验增强：快捷面板、快捷键、粘贴链接识别、深色模式、进度提醒。只操作现有控件。 */
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, props = {}) => Object.assign(document.createElement(tag), props);
  const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* 忽略 */ } } };

  // 主题：没手动选过就跟随系统
  const media = matchMedia('(prefers-color-scheme: dark)');
  const theme = () => store.get('ux-theme') || (media.matches ? 'dark' : 'light');
  const themeBtn = el('button', { type: 'button', className: 'btn btn-quiet', id: 'themeBtn' });
  const paint = () => {
    document.documentElement.dataset.theme = theme();
    themeBtn.textContent = theme() === 'dark' ? '浅色' : '深色';
  };
  themeBtn.onclick = () => { store.set('ux-theme', theme() === 'dark' ? 'light' : 'dark'); paint(); };
  media.addEventListener('change', paint);
  $('settingsBtn')?.before(themeBtn);
  paint();

  const dialog = (html) => {
    const d = el('dialog', { className: 'ux-box', innerHTML: html });
    d.addEventListener('close', () => d.remove());
    d.addEventListener('keydown', (e) => { if (e.key === 'Escape') e.stopPropagation(); });
    d.addEventListener('click', (e) => { if (e.target === d) d.close(); });
    document.body.append(d);
    d.showModal();
    return d;
  };

  // Ctrl/⌘ + K：搜索并执行当前可见的任何按钮
  function palette() {
    if (document.querySelector('dialog:modal')) return;
    const items = [...document.querySelectorAll('button')]
      .filter((b) => !b.disabled && b.getClientRects().length && (b.id || b.matches('.rail-tab')))
      .map((b) => ({ b, name: (b.textContent.trim() || b.getAttribute('aria-label') || b.title).replace(/\s+/g, ' ') }))
      .filter((x) => x.name.length > 1);
    const d = dialog('<input placeholder="想做什么？例如：下载、设置、刷新" aria-label="搜索操作"><div class="ux-list"></div><p class="ux-hint">↑↓ 选择，回车执行。按 / 直接输入标签。把作品或画师链接粘贴到页面空白处即可识别。</p>');
    const input = d.querySelector('input');
    const list = d.querySelector('.ux-list');
    let shown = [], at = 0;
    const run = (x) => { d.close(); x.b.click(); };
    const mark = () => [...list.children].forEach((n, i) => { n.classList.toggle('on', i === at); if (i === at) n.scrollIntoView({ block: 'nearest' }); });
    const draw = () => {
      const q = input.value.trim().toLowerCase();
      shown = items.filter((x) => x.name.toLowerCase().includes(q));
      at = 0;
      list.replaceChildren(...shown.map((x) => el('button', { type: 'button', textContent: x.name, onclick: () => run(x) })));
      if (!shown.length) list.textContent = '没有匹配的操作';
      else mark();
    };
    input.oninput = draw;
    input.onkeydown = (e) => {
      if (e.isComposing) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + shown.length) % (shown.length || 1); mark(); }
      if (e.key === 'Enter' && shown[at]) { e.preventDefault(); run(shown[at]); }
    };
    draw();
    input.focus();
  }

  // 粘贴 / 拖入 Pixiv 链接
  const goGrab = (rail) => {
    if ($('railExpand') && !$('railExpand').hidden) $('railExpand').click();
    document.querySelector(`.rail-tab[data-rail="${rail}"]`)?.click();
  };
  const fill = (id, value) => { const i = $(id); if (!i) return; i.value = value; i.dispatchEvent(new Event('input', { bubbles: true })); i.focus(); };
  function handleLink(text) {
    const m = /pixiv\.net\/(?:en\/)?(artworks|users)\/(\d+)/.exec(text || '');
    if (!m) return false;
    const [, kind, id] = m;
    const acts = kind === 'users'
      ? [['看这位画师的作品', () => { goGrab('grab'); $('tabAuthor')?.click(); fill('authorInput', id); }]]
      : [['打开这个作品', () => { goGrab('extract'); fill('singleIdInput', id); $('singleExtractBtn')?.click(); }],
         ['以它找相似', () => { goGrab('grab'); $('tabWorks')?.click(); fill('idInput', id); }]];
    const d = dialog(`<p class="ux-hint">识别到${kind === 'users' ? '画师' : '作品'} ${id}</p><div class="ux-list"></div>`);
    d.querySelector('.ux-list').append(...acts.map(([name, go]) => el('button', { type: 'button', textContent: name, onclick: () => { d.close(); go(); } })));
    return true;
  }
  const typing = (t) => t.closest?.('input, textarea, select, [contenteditable="true"]');
  document.addEventListener('paste', (e) => { if (!typing(e.target) && handleLink(e.clipboardData.getData('text'))) e.preventDefault(); });
  document.addEventListener('dragover', (e) => { if (e.dataTransfer.types.includes('text/uri-list')) e.preventDefault(); });
  document.addEventListener('drop', (e) => { if (handleLink(e.dataTransfer.getData('text/uri-list'))) e.preventDefault(); });

  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); palette(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey || typing(e.target) || document.querySelector('dialog:modal')) return;
    if (e.key === '/') { e.preventDefault(); goGrab('grab'); $('tabWorks')?.click(); $('tagInput')?.focus(); }
    if (e.key === '?') palette();
  });

  // 下载进度写进标签页标题；结束时页面在后台就用标题提醒
  const bar = $('topProgress'), barFill = $('topProgressFill'), title = document.title;
  if (bar && barFill) {
    let running = false;
    new MutationObserver(() => {
      const pct = Math.round(parseFloat(barFill.style.width) || 0);
      if (!bar.hidden && pct < 100) { running = true; document.title = `${pct}% 下载中 · ${title}`; }
      else if (running) { running = false; document.title = document.hidden ? `下载任务已结束 · ${title}` : title; }
    }).observe(bar, { attributes: true, subtree: true });
    document.addEventListener('visibilitychange', () => { if (!document.hidden && !running) document.title = title; });
  }
})();

// 扫描设置记住上次的选择
for (const id of ['scanGoal', 'scanMax', 'scanFullHits', 'scanKeepMisses', 'scanStyle', 'famAnima', 'famSdxl', 'famUnknown']) {
  const node = document.getElementById(id);
  if (!node) continue;
  const prop = node.type === 'checkbox' ? 'checked' : 'value';
  try {
    const saved = localStorage.getItem(`ux-${id}`);
    if (saved !== null) node[prop] = prop === 'checked' ? saved === 'true' : saved;
    node.addEventListener('change', () => localStorage.setItem(`ux-${id}`, node[prop]));
  } catch { /* 存储不可用就用默认值 */ }
}

// 下载库铺满屏幕（记住选择）
(() => {
  const box = document.getElementById('libraryDialog');
  const btn = document.getElementById('libraryMax');
  if (!box || !btn) return;
  const set = (on) => {
    box.classList.toggle('is-max', on);
    btn.textContent = on ? '还原窗口' : '铺满屏幕';
    btn.setAttribute('aria-pressed', String(on));
    try { localStorage.setItem('ux-lib-max', on ? '1' : ''); } catch { /* 忽略 */ }
  };
  btn.onclick = () => set(!box.classList.contains('is-max'));
  try { set(localStorage.getItem('ux-lib-max') === '1'); } catch { /* 忽略 */ }
  // Esc 也走带动画的关闭
  box.addEventListener('cancel', (e) => { e.preventDefault(); document.getElementById('libraryClose').click(); });
})();

// 下载库筛选可收起（保留搜索框）
(() => {
  const bar = document.querySelector('.library-toolbar');
  if (!bar) return;
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'btn btn-quiet btn-sm lib-fold';
  const set = (on) => { bar.classList.toggle('folded', on); b.textContent = on ? '更多筛选' : '收起筛选'; try { localStorage.setItem('ux-lib-fold', on ? '1' : '0'); } catch { /* 忽略 */ } };
  b.onclick = () => set(!bar.classList.contains('folded'));
  bar.append(b);
  try { set(localStorage.getItem('ux-lib-fold') !== '0'); } catch { set(true); }
})();

// 下载库、主页：默认点图看作品，点“选择”后才勾选
(() => {
  const make = (host, cls, extra) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'btn btn-outline btn-sm vx-pick'; b.textContent = '选择';
    b.onclick = () => { const on = host.classList.toggle(cls); b.textContent = on ? '完成选择' : '选择'; };
    host.classList.add('vx-selectable');
    extra.before(b);
  };
  const lib = document.getElementById('libraryDialog'), bar = document.querySelector('.library-toolbar');
  if (lib && bar) {
    make(lib, 'picking', bar);
    bar.append(lib.querySelector('.vx-pick'));
    const fav = document.createElement('button');
    fav.type = 'button'; fav.className = 'btn btn-outline btn-sm vx-only'; fav.textContent = '加入收藏';
    const exp = document.createElement('button');
    exp.type = 'button'; exp.className = 'btn btn-outline btn-sm vx-only'; exp.textContent = '复制到导出';
    exp.onclick = async () => {
      const ids = [...lib.querySelectorAll('.library-card.is-selected')].map((n) => Number((n.dataset.dir.match(/\d{5,}/) || [])[0])).filter(Boolean);
      const r = await window.vxPost('/api/export', { ids });
      exp.textContent = ids.length ? `已复制 ${r.copied} 张，跳过 ${r.skipped} 张` : '先勾选作品';
    };
    bar.append(exp);
    fav.onclick = async () => {
      const ids = [...lib.querySelectorAll('.library-card.is-selected .library-card-cover')].map((n) => Number((n.closest('.library-card').dataset.dir.split('/').pop().match(/\d{5,}/) || [])[0])).filter(Boolean);
      if (!ids.length) { fav.textContent = '先勾选作品'; return; }
      const data = await window.vxPost('/api/lookup', { ids });
      for (const item of data.items || []) await window.vxFav(item);
      fav.textContent = `已收藏 ${(data.items || []).length} 个`;
    };
    bar.append(fav);
  }
  const grid = document.getElementById('grid');
  const dl = document.getElementById('downloadBtn') || [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === '下载所选');
  if (grid && dl) make(document.body, 'home-picking', dl);
  document.addEventListener('click', (e) => {
    const card = e.target.closest('#grid .card, .library-card');
    // 「数据残留」角标是可点击的 span，不能让下面的整卡点图看大图逻辑先截住。
    if (!card || e.target.closest('button:not(.library-card-cover), a, input, label, .is-clickable, [role="button"]')) return;
    const inLib = card.classList.contains('library-card');
    const picking = inLib ? lib.classList.contains('picking') : document.body.classList.contains('home-picking');
    if (picking) { e.preventDefault(); e.stopPropagation(); card.querySelector('input[type=checkbox]')?.click(); return; }
    if (!inLib) {
      const item = window.vxSnapshot().items.find((x) => String(x.id) === card.dataset.id);
      if (item) { e.preventDefault(); e.stopPropagation(); dispatchEvent(new CustomEvent('vx-open', { detail: item })); }
    }
  }, true);
})();

// 扫描记忆：有 AI 数据的作品统一只打一个小角标
(() => {
  let known = {};
  const mark = () => document.querySelectorAll('.card[data-id], .au-card[data-id]').forEach((c) => c.classList.toggle('has-ai', !!known[c.dataset.id]));
  const pull = async () => { try { known = (await window.vxPost('/api/store', { key: 'ai' })).value || {}; mark(); } catch { /* 下次再试 */ } setTimeout(pull, 4000); };
  addEventListener('load', () => setTimeout(pull, 800));
  new MutationObserver(mark).observe(document.body, { childList: true, subtree: true });
})();

// 用统一样式的下拉菜单替换系统自带的白色弹层
(() => {
  let menu = null;
  const close = () => { menu?.remove(); menu = null; };
  const open = (s) => {
    close();
    menu = document.createElement('div');
    menu.className = 'vx-menu';
    for (const o of s.options) {
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = o.textContent; b.disabled = o.disabled;
      if (o.selected) b.className = 'on';
      b.onclick = (e) => { e.stopPropagation(); s.value = o.value; s.dispatchEvent(new Event('input', { bubbles: true })); s.dispatchEvent(new Event('change', { bubbles: true })); close(); };
      menu.append(b);
    }
    (s.closest('dialog[open]') || document.body).append(menu);
    const r = s.getBoundingClientRect(), h = Math.min(menu.scrollHeight, 300);
    menu.style.cssText = `left:${r.left}px;min-width:${r.width}px;top:${r.bottom + h + 8 > innerHeight ? Math.max(8, r.top - h - 4) : r.bottom + 4}px`;
  };
  document.addEventListener('mousedown', (e) => {
    const s = e.target.closest('select');
    if (s && !s.multiple && !s.disabled) { e.preventDefault(); s.focus(); open(s); } else if (!e.target.closest('.vx-menu')) close();
  }, true);
  addEventListener('resize', close);
  document.addEventListener('scroll', (e) => { if (e.target !== menu) close(); }, true);
})();

// 内置背景：点一下就套用（走和“选择本地图片”同一条上传通道，所以会被保存，也能存进外观预设）
(() => {
  const pick = document.getElementById('bgPick'), file = document.getElementById('bgFile');
  if (!pick || !file) return;
  const row = document.createElement('div');
  row.className = 'bg-builtin';
  const title = document.createElement('span');
  title.className = 'hint'; title.textContent = '内置背景';
  row.append(title);
  for (const [name, src, thumb] of [['樱花', '/backgrounds/sakura.jpg', '/backgrounds/sakura_thumb.jpg']]) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'bg-thumb'; b.title = name;
    b.innerHTML = `<img alt="" src="${thumb}"><span>${name}</span>`;
    b.onclick = async () => {
      b.disabled = true;
      try {
        const blob = await (await fetch(src)).blob();
        const dt = new DataTransfer();
        dt.items.add(new File([blob], `${name}.jpg`, { type: 'image/jpeg' }));
        file.files = dt.files;
        file.dispatchEvent(new Event('change', { bubbles: true }));
        // 配一组看起来舒服的外观参数；滑块之后仍可随意调整
        for (const [id, v] of [['cardAlpha', 80], ['glassBlur', 12], ['maskBlur', 8]]) {
          const r = document.getElementById(id);
          if (r) { r.value = v; r.dispatchEvent(new Event('input', { bubbles: true })); }
        }
      } finally { b.disabled = false; }
    };
    row.append(b);
  }
  pick.parentElement.after(row);
})();

}

/* ═══ viewer ═══ */
{
/* 看图器增强：打开即读取生成参数、信息分主次、过渡动画 */
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const viewer = $('libViewer'), img = $('libViewerImg'), right = $('libViewerRight'), left = $('libViewerLeftBody');

  // 从点击位置放大弹出
  let point = null;
  document.addEventListener('pointerdown', (e) => { point = [e.clientX, e.clientY]; }, true);
  for (const box of [viewer, $('browseViewer'), $('browseWindow')]) {
    if (!box) continue;
    new MutationObserver(() => { if (!box.hidden && point) box.style.transformOrigin = `${point[0]}px ${point[1]}px`; })
      .observe(box, { attributes: true, attributeFilter: ['hidden'] });
  }
  // 翻页淡入
  for (const pic of [img, $('bvImg')]) pic?.addEventListener('load', () => pic.animate([{ opacity: 0.2, transform: 'scale(.985)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: 'ease-out' }));
  // 挪到 body 下：不再受下载库页面的滚动和变换影响
  for (const box of [viewer, $('browseViewer')]) if (box) document.body.append(box);
  if (!viewer || !img || !right || !left) return;
  const side = el('div', 'vx-side'), body = viewer.querySelector('.library-viewer-body');
  side.append(right, $('libViewerLeft'), viewer.querySelector('.library-viewer-actions'));
  body.append(side);
  // 只有一页时不显示翻页和缩略图
  const thumbs = $('libViewerThumbs');
  new MutationObserver(() => viewer.classList.toggle('vx-single', thumbs.children.length < 2)).observe(thumbs, { childList: true });
  const browseThumbs = $('bvThumbs'), browseViewerBox = $('browseViewer');
  if (browseThumbs && browseViewerBox) {
    new MutationObserver(() => browseViewerBox.classList.toggle('vx-single', browseThumbs.children.length < 2))
      .observe(browseThumbs, { childList: true });
  }

  // 关闭前先播收起动画
  let closing = false;
  $('libViewerClose').addEventListener('click', (e) => {
    if (closing) { closing = false; return; }
    e.stopImmediatePropagation();
    viewer.classList.add('vx-out');
    setTimeout(() => { viewer.classList.remove('vx-out'); closing = true; e.target.click(); }, 170);
  }, true);

  const heading = right.querySelector('h4');
  if (heading) heading.textContent = '生成参数';
  const params = el('div');
  right.append(params);
  const original = [$('libViewerMetadata'), $('libViewerMetaState')];

  const block = (title, text) => {
    const head = el('div', 'vx-label', title), copy = el('button', 'vx-copy', '复制');
    copy.type = 'button';
    copy.onclick = () => navigator.clipboard.writeText(text).then(() => { copy.textContent = '已复制'; }, () => { copy.textContent = '复制失败'; });
    head.append(copy);
    return [head, el('div', 'vx-text', text)];
  };
  const fromSummary = (m) => {
    const nodes = [], texts = [];
    if (m.positive) texts.push(...block('提示词', m.positive));
    if (m.negative) texts.push(...block('反向提示词', m.negative));
    const grid = el('div', 'vx-grid');
    for (const [value, name] of [[m.model, '模型'], [m.sampler, '采样器'], [m.steps, '步数'], [m.cfg, 'CFG'], [m.seed, '种子'], [m.size, '尺寸']]) {
      if (!value) continue;
      const cell = el('div', '', value);
      cell.prepend(el('small', '', name));
      grid.append(cell);
    }
    if ((m.loras || []).length) { const cell = el('div', 'vx-wide', m.loras.join('\n')); cell.prepend(el('small', '', `LoRA（${m.loras.length}）`)); grid.append(cell); }
    // 模型和参数放前面，长提示词放后面并限制高度
    nodes.push(grid, ...texts);
    return nodes;
  };
  const show = (fields, summary) => {
    if (summary) {
      const all = Object.entries(fields).map(([k, v]) => `${k}\n${v}`).join('\n\n');
      const full = block('完整参数（原始）', all);
      full[0].classList.add('vx-full');
      params.replaceChildren(...fromSummary(summary), ...full);
      return;
    }
    const a1111 = String(Object.values(fields).find((v) => /Steps:\s*\d/.test(v)) || '');
    const nodes = [];
    if (/Steps:\s*\d/.test(a1111)) {
      const cut = a1111.lastIndexOf('Steps:');
      const [prompt, negative = ''] = a1111.slice(0, cut).split('Negative prompt:');
      if (prompt.trim()) nodes.push(...block('提示词', prompt.trim()));
      if (negative.trim()) nodes.push(...block('反向提示词', negative.trim()));
      const grid = el('div', 'vx-grid');
      for (const [key, name] of [['Model', '模型'], ['Sampler', '采样器'], ['Steps', '步数'], ['CFG scale', 'CFG'], ['Seed', '种子'], ['Size', '尺寸']]) {
        const m = new RegExp(`(?:^|, )${key}: ([^,\\n]+)`).exec(a1111.slice(cut));
        if (!m) continue;
        const cell = el('div', '', m[1]);
        cell.prepend(el('small', '', name));
        grid.append(cell);
      }
      const full = block('完整参数', a1111);
      full[0].classList.add('vx-full');
      nodes.push(grid, ...full);
    } else {
      for (const [key, value] of Object.entries(fields)) nodes.push(...block(key, String(value)));
    }
    params.replaceChildren(...nodes);
  };

  let token = null, turn = 0;
  img.addEventListener('load', async () => {
    const src = img.src, mine = ++turn;
    if (viewer.hidden || /favicon/.test(src)) return;
    // 读到参数才显示参数区
    viewer.classList.add('vx-none');
    params.replaceChildren();
    original.forEach((n) => { if (n) n.hidden = true; });
    try {
      token ??= (await (await fetch('/api/config')).json()).api_token;
      const blob = await (await fetch(src)).blob();
      const ext = (blob.type.split('/')[1] || 'png').replace('jpeg', 'jpg');
      const data = await (await fetch('/api/inspect/local', { method: 'POST', headers: { 'X-API-Token': token, 'X-File-Name': `view.${ext}`, 'Content-Type': 'application/octet-stream' }, body: blob })).json();
      if (mine !== turn) return;
      const fields = data.fields || {};
      if (data.has_ai_markers && Object.keys(fields).length) {
        show(fields, data.summary);
        viewer.classList.remove('vx-none');
      }
    } catch {
      /* 读不到就保持隐藏 */
    }
  });

  // 左侧信息：只留要紧的，其余折叠
  const more = el('button', 'vx-copy', '更多信息');
  more.type = 'button';
  more.onclick = () => { more.textContent = left.classList.toggle('vx-all') ? '收起' : '更多信息'; };
  left.after(more);
  const minor = /^(作品 ID|类型|页数|收藏|来源|下载时间|文件大小|R-18|作品标题|目录)/;
  const tidy = () => {
    let rows = [...left.children];
    while (rows.length === 1) rows = [...rows[0].children];
    rows.forEach((row) => row.classList.toggle('vx-minor', minor.test(row.textContent.trim())));
  };
  new MutationObserver(tidy).observe(left, { childList: true, subtree: true });
})();

}

/* ═══ tabs ═══ */
{
/* 标签页：把下载库、逛逛、画师页、导航页变成可切换的页面，切走时只隐藏，状态不丢 */
window.vxFadeOut = (node, done) => { node.classList.add('pg-out'); setTimeout(done, 150); };
window.vxTabs = (() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const save = (k, v) => { try { localStorage.setItem(k, v); } catch { /* 忽略 */ } };
  const read = (k) => { try { return localStorage.getItem(k); } catch { return null; } };

  const bar = el('nav', 'tb'), list = el('div', 'tb-list');
  const plus = el('button', 'tb-plus', '+'), fold = el('button', 'tb-fold');
  plus.title = '导航页'; bar.append(list, plus, fold);
  document.querySelector('header.topbar').after(bar);

  const home = { key: 'home', title: '主页' };
  let tabs = [home], active = home, restoring = true;
  const closed = [];

  const persist = () => { if (!restoring) save('vx-tabs', JSON.stringify({ active: active.key, tabs: tabs.slice(1).map(({ key, data }) => ({ key, data })) })); };
  const place = () => document.documentElement.style.setProperty('--tb-bottom', `${Math.max(0, bar.getBoundingClientRect().bottom)}px`);

  let homeY = 0;
  function activate(tab) {
    // 离开主页记住滚动位置并回到顶端，标签栏位置才算得准
    if (active === home && tab !== home) { homeY = scrollY; scrollTo({ top: 0, behavior: 'instant' }); }
    const back = active !== home && tab === home;
    active = tab;
    // 切页时收起所有浮层
    document.querySelectorAll('.dd, #appearancePop').forEach((n) => { n.hidden = true; });
    // 非当前页整个移出渲染，同时记住各处滚动位置
    tabs.forEach((t) => {
      if (!t.page) return;
      const off = t.page.classList.contains('tb-off');
      if (t !== tab && !off) t.sy = [t.page, ...t.page.querySelectorAll('*')].filter((n) => n.scrollTop).map((n) => [n, n.scrollTop]);
      t.page.classList.toggle('tb-off', t !== tab);
      if (t === tab && off) (t.sy || []).forEach(([n, y]) => { n.scrollTop = y; });
    });
    document.body.classList.toggle('vx-away', tab !== home);
    // 切换标签时关掉浮着的看图层
    for (const [box, x] of [['libViewer', 'libViewerClose'], ['browseViewer', 'bvClose']]) if (!$(box).hidden) $(x).click();
    // 非主页时锁住主页滚动
    document.body.style.overflow = tab === home ? '' : 'hidden';
    if (tab === home) document.body.classList.remove('browse-open');
    if (back) scrollTo({ top: homeY, behavior: 'instant' });
    else if (tab !== home) requestAnimationFrame(() => { scrollTo({ top: 0, behavior: 'instant' }); place(); });
    place(); draw(); persist();
  }

  function remove(tab) {
    const i = tabs.indexOf(tab);
    if (i < 1) return;
    tabs.splice(i, 1);
    closed.push({ key: tab.key, data: tab.data });
    activate(active === tab ? tabs[i - 1] : active);
  }
  const close = (tab) => { if (tab !== home) { tab.close(); } };

  function add(tab, background) {
    const old = tabs.find((t) => t.key === tab.key);
    if (old) { if (!background) activate(old); return false; }
    tab.page.classList.add('tb-page');
    tabs.push(tab);
    activate(background ? active : tab);
    return true;
  }

  function menu(e, tab) {
    const at = tabs.indexOf(tab);
    window.vxMenu.show(e, [
      [tab !== home && { label: '关闭', run: () => close(tab) }],
      [{ label: '关闭其他', run: () => tabs.slice(1).filter((t) => t !== tab).forEach(close) },
       { label: '关闭右侧', disabled: at >= tabs.length - 1, run: () => tabs.slice(at + 1).forEach(close) }],
    ]);
  }

  let dragged = null;
  function draw() {
    list.replaceChildren(...tabs.map((tab) => {
      const node = el('div', `tb-tab${tab === active ? ' on' : ''}`);
      node.style.animation = tab.drawn ? 'none' : ''; tab.drawn = true;
      node.title = tab.title;
      node.append(el('span', '', tab.title));
      node.onclick = () => activate(tab);
      node.oncontextmenu = (e) => menu(e, tab);
      if (tab === home) return node;
      const x = el('button', '', '×');
      x.onclick = (e) => { e.stopPropagation(); close(tab); };
      node.append(x);
      node.onauxclick = (e) => { if (e.button === 1) close(tab); };
      node.onmousedown = (e) => { if (e.button === 1) e.preventDefault(); };
      node.draggable = true;
      node.ondragstart = (e) => { dragged = tab; e.dataTransfer.setData('text/plain', tab.title); };
      node.ondragover = (e) => { if (dragged) e.preventDefault(); };
      node.ondrop = (e) => {
        e.preventDefault(); e.stopPropagation();
        if (!dragged || dragged === tab) return;
        const to = tabs.indexOf(tab);
        tabs.splice(tabs.indexOf(dragged), 1);
        tabs.splice(to, 0, dragged);
        dragged = null; draw(); persist();
      };
      return node;
    }));
  }

  // 现有窗口：打开就成为标签，关闭就移除标签
  function watch(key, title, node, isOpen, closeId) {
    const tab = { key, title, page: node, close: () => $(closeId).click() };
    let was = false;
    new MutationObserver(() => {
      const now = isOpen();
      if (now === was) return;
      was = now;
      if (now) add(tab); else { node.classList.remove('tb-page', 'tb-off'); remove(tab); }
    }).observe(node, { attributes: true, attributeFilter: ['open', 'hidden'] });
    return tab;
  }
  const library = $('libraryDialog'), browse = $('browseWindow');
  library.showModal = () => library.show(); // 作为页面打开，不挡住标签栏
  watch('library', '下载库', library, () => library.open, 'libraryClose');
  watch('browse', '逛逛', browse, () => !browse.hidden, 'browseCloseBtn');
  // 已打开时再点入口，直接切过去
  const openLibrary = () => { const t = tabs.find((x) => x.key === 'library'); if (t) activate(t); else $('libraryBtn').click(); };
  const openBrowse = () => {
    const t = tabs.find((x) => x.key === 'browse');
    if (t) activate(t); else [...document.querySelectorAll('.tabs button')].find((b) => b.textContent.includes('逛逛'))?.click();
  };
  window.vxOpenBrowse = openBrowse;
  $('libraryBtn').addEventListener('click', (e) => { const t = tabs.find((x) => x.key === 'library'); if (t) { e.stopImmediatePropagation(); activate(t); } }, true);

  // 导航页
  function openNav() {
    if (tabs.some((t) => t.key === 'nav')) { activate(tabs.find((t) => t.key === 'nav')); return; }
    const page = el('section', 'tb-nav'), cards = el('div', 'tb-cards');
    for (const [name, go] of [['下载库', openLibrary], ['逛逛', openBrowse], ['去主页抓取', () => activate(home)], ['收藏的作品', () => window.vxOpenFavs()]]) {
      const b = el('button', '', name); b.onclick = go; cards.append(b);
    }
    page.append(cards);
    document.body.append(page);
    const tab = { key: 'nav', title: '导航页', page, close: () => { window.vxFadeOut(page, () => page.remove()); remove(tab); } };
    add(tab);
  }
  plus.onclick = openNav;

  const setFold = (on) => {
    document.body.classList.toggle('top-folded', on);
    fold.textContent = on ? '﹀' : '︿';
    fold.title = on ? '展开顶栏' : '收起顶栏';
    save('vx-fold', on ? '1' : ''); place();
  };
  fold.onclick = () => setFold(!document.body.classList.contains('top-folded'));
  addEventListener('resize', place);
  addEventListener('scroll', place, { passive: true });
  setFold(read('vx-fold') === '1');
  draw();

  const reopen = (entry) => {
    if (!entry) return;
    if (entry.key === 'library') openLibrary();
    else if (entry.key === 'browse') openBrowse();
    else if (entry.key === 'nav') openNav();
    else if (entry.key.startsWith('author:')) window.vxOpenAuthor?.(entry.data);
    else window.vxReopen?.(entry);
  };
  addEventListener('keydown', (e) => { if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 't') { e.preventDefault(); reopen(closed.pop()); } });
  // 恢复上次的标签（等主程序初始化完）
  addEventListener('load', () => setTimeout(() => {
    let last = null;
    try { last = JSON.parse(read('vx-tabs')); } catch { /* 忽略 */ }
    (last?.tabs || []).forEach(reopen);
    // 下载库和逛逛要等界面打开后才登记，稍后再按保存的顺序排好
    setTimeout(() => {
      const order = ['home', ...(last?.tabs || []).map((t) => t.key)];
      tabs.sort((x, y) => order.indexOf(x.key) - order.indexOf(y.key));
      restoring = false;
      activate(tabs.find((t) => t.key === last?.active) || home);
    }, 500);
  }, 700));

  new ResizeObserver(place).observe(bar);
  new ResizeObserver(place).observe(document.body);
  return { add, remove, activate, current: () => active, closeKey: (key) => tabs.find((t) => t.key === key)?.close() };
})();

}

/* ═══ author ═══ */
{
/* 作者栏与作者主页 */
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const btn = (text, fn, cls = 'btn btn-outline btn-sm') => { const b = el('button', cls, text); b.type = 'button'; b.onclick = () => fn(b); return b; };
  let token;
  const post = async (path, body, retried = false) => {
    token ??= (await (await fetch('/api/config')).json()).api_token;
    const res = await fetch(path, { method: 'POST', headers: { 'X-API-Token': token, 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const data = await res.json();
    // 服务重启后 api_token 会变；增强面板的请求也要自动换新 token 重试一次。
    if (res.status === 403 && !retried && /API Token/i.test(data.error || '')) {
      token = (await (await fetch('/api/config')).json()).api_token;
      return post(path, body, true);
    }
    if (data.ok === false) throw new Error(data.error || '请求失败');
    return data;
  };
  // 执行操作并把结果写回按钮
  const act = async (b, work, done) => {
    // done 可以是文字，也可以是根据结果生成文字的函数
    b.disabled = true; b.title = '';
    try { const r = await work(); if (typeof done === 'function') b.textContent = done(r); else if (done) b.textContent = done; } catch (e) { b.textContent = '没成功，点此重试'; b.title = window.vxFriendly(e); window.vxFail(e); }
    b.disabled = false;
  };
  const follows = new Map();
  const followButton = (user) => {
    if (!follows.has(user.id)) follows.set(user.id, !!user.followed);
    let armed = 0, busy = false, failed = false;
    const b = btn('', async () => {
      const on = follows.get(user.id);
      if (on && !armed) { armed = setTimeout(() => { armed = 0; paint(); }, 3000); paint(); return; }  // 取消关注要再点一次确认
      clearTimeout(armed); armed = 0; busy = true; failed = false; paint();
      try {
        await post('/api/user/follow', { user_id: user.id, remove: on });
        follows.set(user.id, !on);
        dispatchEvent(new CustomEvent('vx-follow', { detail: user.id }));
      } catch (e) { failed = true; b.title = window.vxFriendly(e); window.vxFail(e); setTimeout(() => { failed = false; paint(); }, 3000); }
      busy = false; paint();
    }, 'btn btn-sm fo');
    function paint() {
      const on = follows.get(user.id);
      b.className = `btn btn-sm fo ${failed ? 'fo-fail' : armed ? 'fo-arm' : on ? 'fo-on' : 'fo-off'}`;
      b.disabled = busy;
      b.textContent = busy ? (on ? '处理中…' : '关注中…') : failed ? '没成功，点击重试' : armed ? '确认取消关注' : on ? '已关注' : '关注';
    }
    addEventListener('vx-follow', (e) => { if (e.detail === user.id) paint(); });
    paint();
    return b;
  };
  const who = (user, open) => {
    const b = btn('', open || (() => {}), 'au-who');
    const img = el('img'); img.alt = ''; img.src = user.avatar || '/favicon.svg';
    const text = el('span'); text.append(el('b', '', user.name), el('small', '', `ID ${user.id}`));
    b.append(img, text);
    return b;
  };

  addEventListener('vx-work', async ({ detail }) => {
    const head = $(detail.box)?.querySelector('.library-viewer-head');
    if (!head) return;
    head.querySelector('.au-bar')?.remove();
    const bar = el('div', 'au-bar');
    bar.dataset.work = detail.id;
    head.lastElementChild.before(bar);
    try {
      const user = await post('/api/user/profile', { user_id: detail.author?.id, work_id: detail.id });
      const face = who(user, () => { $(detail.box === 'libViewer' ? 'libViewerClose' : 'bvClose').click(); openAuthor(user); });
      face.title = '左键打开作者页，中键在后台打开';
      face.onauxclick = (e) => { if (e.button === 1) openAuthor(user, true); };
      face.onmousedown = (e) => { if (e.button === 1) e.preventDefault(); };
      bar.append(face, followButton(user));
    } catch (e) {
      // 读不到账号信息时，仍显示本地记录的作者名
      bar.append(el('span', 'hint', `${detail.author?.name || '作者'}${/refresh_token|连接/.test(e.message) ? '（未连接账号）' : '（读取失败）'}`));
    }
  });

  // 报错统一翻译成“发生了什么 + 可以怎么办”
  window.vxFriendly = (e) => {
    const m = String((e && e.message) || e || '');
    if (/refresh_token|未连接|尚未|401/.test(m)) return '还没有连接 Pixiv 账号。请到“设置”里连接后再试。';
    if (/429|too many|频繁|limit/i.test(m)) return 'Pixiv 限制了请求频率。请等几分钟再试。';
    if (/Failed to fetch|NetworkError|timeout|超时|Timeout|ECONN|连接失败/i.test(m)) return '网络连不上 Pixiv。请检查网络，或到“线路测试”换一条线路。';
    if (/403|权限|private/i.test(m)) return 'Pixiv 拒绝了这个操作，可能需要重新连接账号。';
    return m || '操作没有成功，请稍后再试。';
  };
  window.vxFail = (e) => window.vxToast?.(window.vxFriendly(e), 'error');
  const pages = new Map();
  window.vxOpenAuthor = (user) => openAuthor(user);
  window.vxOpenAuthorById = async (id) => openAuthor(await post('/api/user/profile', { user_id: id }));
  function openAuthor(user, background) {
    openList({
      key: `author:${user.id}`, title: user.name, data: user, filters: true,
      head: [who(user), el('span', 'hint', `${user.total} 个作品`), followButton(user)],
      actions: [['收藏', async (list) => { for (const x of list) await window.vxFav(x); }]],
      fetch: (filter, cursor) => post('/api/preview', { mode: 'user', user_id: user.id, r18: filter !== 'safe', r18_only: filter === 'r18', exclude_r18g: true, work_type: 'all', limit: 30, cursor }),
    }, background);
  }
  window.vxOpenList = openList;
  window.vxPost = post;
  function openList(spec, background) {
    const existing = pages.get(spec.key);
    if (existing) { if (!background) window.vxTabs.activate(existing); return existing; }
    const box = el('dialog', 'au-page');
    const top = el('header'), tabs = el('div', 'au-row'), tools = el('div', 'au-row au-tools');
    const grid = el('div', 'au-grid'), status = el('p', 'hint');
    const picked = new Map();
    let filter = 'all', cursor = '', turn = 0, selecting = false;
    top.append(...spec.head, btn('关闭', () => tab.close(), 'au-close'));
    const sync = () => {
      number.textContent = `已选 ${picked.size}`;
      [...bulk.querySelectorAll('button')].forEach((b) => { b.disabled = !picked.size; });
      [...grid.children].forEach((n) => n.classList.toggle('on', picked.has(Number(n.dataset.id))));
    };
    const mode = (on) => {
      selecting = on; if (!on) picked.clear();
      box.classList.toggle('selecting', on);
      bulk.hidden = !on; toggle.textContent = on ? '完成' : '选择'; sync();
    };
    const card = (item) => {
      const node = el('article', 'au-card');
      node.dataset.id = item.id;
      node.dataset.ai = item.is_ai ? '1' : '';
      const pic = btn('', () => {
        if (!selecting) { dispatchEvent(new CustomEvent('vx-open', { detail: item })); return; }
        if (!picked.delete(item.id)) picked.set(item.id, item);
        sync();
      }, 'au-pic');
      const img = el('img'); img.loading = 'lazy'; img.src = item.thumb_url; img.alt = item.title;
      pic.append(img);
      const marks = el('span', 'au-marks');
      for (const [on, text] of [[item.x_restrict, 'R-18'], [item.pixiv, '♥ P站']]) if (on) marks.append(el('i', '', text));
      pic.append(marks);
      const line = el('div', 'au-line');
      line.append(el('p', '', item.title));
      if (!spec.local) {
        const fav = btn('☆', (b) => act(b, () => window.vxFav(item), '★'), 'au-fav');
        fav.title = '收藏';
        line.append(fav);
      }
      node.append(pic, line);
      // 右键：选择模式下点在已选作品上，就对所有已选的操作
      node.addEventListener('contextmenu', (e) => {
        const sel = selecting && picked.has(item.id) ? chosen() : [item];
        window.vxMenu.show(e, window.vxItemMenu(sel, { local: spec.local, extra: spec.menu ? spec.menu(sel, () => load(true)) : null }));
      });
      return node;
    };
    const load = async (reset) => {
      const mine = ++turn;
      if (reset) { cursor = ''; grid.replaceChildren(); picked.clear(); }
      status.textContent = '读取中…'; more.hidden = true;
      try {
        const data = await spec.fetch(filter, cursor);
        if (mine !== turn) return;
        grid.append(...(data.items || []).map(card));
        cursor = data.next_cursor || '';
        status.textContent = grid.children.length ? '' : '这里还没有作品';
        more.hidden = !cursor; sync();
      } catch (e) { if (mine === turn) { status.textContent = `读取失败：${window.vxFriendly(e)}`; more.hidden = false; } }
    };
    for (const [value, name] of [['all', '全部'], ['safe', '非 R-18'], ['r18', 'R-18']]) {
      const tab = btn(name, () => { filter = value; [...tabs.children].forEach((t) => t.setAttribute('aria-pressed', t === tab)); load(true); });
      tab.setAttribute('aria-pressed', value === 'all');
      tabs.append(tab);
    }
    const chosen = () => [...picked.values()];
    const scanIds = async (b) => {
      const list = chosen();
      for (let i = 0; i < list.length; i += 8) {
        b.textContent = `扫描中 ${i}/${list.length}`;
        const { results = {} } = await post('/api/browse/scan', { ids: list.slice(i, i + 8).map((x) => x.id) });
        list.slice(i, i + 8).forEach((x) => { if (results[x.id]?.ok) x.ai = !!results[x.id].ai; });
      }
      await spec.saved?.();
      list.forEach((x) => grid.querySelector(`[data-id="${x.id}"]`)?.replaceWith(card(x)));
      sync();
    };
    const toggle = btn('选择', () => mode(!selecting));
    const bulk = el('div', 'au-bulk'), number = el('span');
    bulk.append(number,
      btn('全选', () => { [...grid.children].forEach((n) => { const x = items().get(Number(n.dataset.id)); if (x) picked.set(x.id, x); }); sync(); }),
      btn('下载', (b) => act(b, () => post('/api/download', { items: chosen() }), (r) => (r.new ? `已加入下载 ${r.new} 个${r.already ? `，已在库 ${r.already}` : ''}${r.queued ? `，队列中 ${r.queued}` : ''}` : `没有新作品：已在库 ${r.already}，队列中 ${r.queued}`))),
      ...(spec.actions || []).map(([name, run]) => btn(name, (b) => act(b, () => run(chosen(), () => load(true)), (r) => (typeof r === 'string' ? r : name)))));
    const known = new Map();
    const items = () => known;
    const fetchRaw = spec.fetch;
    spec = { ...spec, fetch: async (...a) => { const data = await fetchRaw(...a); (data.items || []).forEach((x) => known.set(x.id, x)); return data; } };
    const more = btn('加载更多', () => load(false));
    tools.append(toggle, ...(spec.extra || []), btn('', () => load(true), 'au-reload'), bulk);
    tabs.hidden = !spec.filters;
    bulk.hidden = true;
    box.append(top, ...(spec.bar ? [spec.bar] : []), tabs, tools, grid, status, more);
    document.body.append(box);
    box.show();
    const tab = {
      key: spec.key, title: spec.title, data: spec.data, page: box,
      close: () => { pages.delete(spec.key); window.vxFadeOut(box, () => { box.close(); box.remove(); }); window.vxTabs.remove(tab); },
    };
    tab.reload = () => load(true);
    pages.set(spec.key, tab);
    window.vxTabs.add(tab, background);
    load(true);
    return tab;
  }
})();

}

/* ═══ scan ═══ */
{
/* 扫描设置与自动扫描：只扫被标为 AI 的作品，结果永久记住（数据库），之后任何页面直接标出 */
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const KEY = 'vx-scan';
  const cfg = { on: false, conc: 3, untagged: false };
  try { Object.assign(cfg, JSON.parse(localStorage.getItem(KEY)) || {}); } catch { /* 用默认值 */ }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(cfg)); } catch { /* 忽略 */ } };
  const known = {}, asked = new Set(), flying = new Set(), failed = new Map(), queue = [];
  let active = 0, total = 0, done = 0;

  // 状态：1 非AI　2 AI（无残留）　3 数据残留
  window.vxState = (item) => (known[item.id]?.[0] ? '3' : known[item.id] && item.is_ai ? '2' : item.is_ai ? '2' : '1');
  window.vxMemoLoad = async (ids) => {
    const need = ids.filter((i) => !asked.has(i));
    for (let i = 0; i < need.length; i += 400) {
      const part = need.slice(i, i + 400);
      Object.assign(known, (await window.vxPost('/api/memo', { ids: part })).memo);
      part.forEach((x) => asked.add(x));
    }
  };

  const cards = () => [...document.querySelectorAll('.card[data-id], .au-card[data-id], .browse-card[data-id], .library-card[data-dir]')].map((c) => {
    const id = c.dataset.id || (c.dataset.dir.match(/\d{5,}/) || [])[0];
    return id ? { c, id: String(id) } : null;
  }).filter(Boolean);
  const paint = () => cards().forEach(({ c, id }) => {
    const m = known[id];
    if (!m) c.dataset.st = '';
    else if (m[0]) {
      // 已经有「有数据残留」角标的卡片不再叠加一个 data-st 伪元素角标。
      c.dataset.st = c.classList.contains('has-residue') ? '' : '3';
    } else {
      c.dataset.st = c.dataset.ai === '1' ? '2' : '';
    }
  });

  let timer = 0;
  const refresh = () => {
    // 重建卡片时先用已有记忆同步补回角标，避免滚动加载时标记晚一拍出现而闪烁。
    paint();
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const list = cards();
      try { await window.vxMemoLoad([...new Set(list.map((x) => x.id))].filter((i) => !asked.has(i))); } catch { return; }
      paint();
      if (!cfg.on) return;
      const now = Date.now();
      failed.forEach((until, id) => { if (until <= now) failed.delete(id); });
      for (const { c, id } of list) {
        if (c.classList.contains('browse-card') || known[id] || flying.has(id) || failed.has(id) || !(c.dataset.ai === '1' || (cfg.untagged && c.dataset.ai === ''))) continue;
        flying.add(id); queue.push(id); total++;
      }
      pump();
    }, 250);
  };
  async function pump() {
    while (active < cfg.conc && queue.length) {
      const ids = queue.splice(0, 4);
      active++;
      window.vxPost('/api/browse/scan', { ids, quick: true }).then(({ results = {} }) => {
        for (const id of ids) {
          flying.delete(id); done++;
          const r = results[id];
          if (r?.ok) { known[id] = [r.ai ? 1 : 0, 0]; failed.delete(id); }
          else failed.set(id, Date.now() + 60000);
        }
        paint();
      }).catch(() => ids.forEach((id) => {
        flying.delete(id); done++;
        failed.set(id, Date.now() + 60000);
      })).finally(() => { active--; status(); pump(); });
    }
    status();
  }

  // 扫描设置面板
  const btn = el('button', 'btn btn-quiet', '扫描设置');
  const ico = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3M4 12h16"/></svg>';
  btn.id = 'scanSettingsBtn';
  btn.type = 'button';
  const panel = el('div', 'dd scan-panel');
  panel.hidden = true;
  const line = (title, node) => { const l = el('label', 'sp-row'); l.append(el('span', '', title), node); return l; };
  const box = (key) => { const c = el('input'); c.type = 'checkbox'; c.checked = cfg[key]; c.onchange = () => { cfg[key] = c.checked; if (key === 'on' && c.checked) failed.clear(); save(); refresh(); status(); }; return c; };
  const conc = el('select');
  for (let i = 1; i <= 5; i++) conc.add(new Option(`${i} 个`, i, false, i === cfg.conc));
  conc.onchange = () => { cfg.conc = Number(conc.value); save(); };
  const note = el('p', 'hint');
  const local = el('button', 'btn btn-outline btn-sm', '检查本地全部作品');
  local.type = 'button';
  local.onclick = async () => { await window.vxPost('/api/memo/local', { action: 'start' }); watch(); };
  async function watch() {
    const s = await window.vxPost('/api/memo/local', {});
    local.textContent = s.running ? `检查中 ${s.done}/${s.total}` : s.total ? `已检查 ${s.done} 个，再检查一遍` : '检查本地全部作品';
    if (s.running) setTimeout(watch, 1500); else refresh();
  }
  panel.append(el('strong', '', '自动扫描'),
    line('开启（只扫 AI 作品，结果永久记住）', box('on')), line('同时扫描数', conc), line('也扫描没打标签的作品', box('untagged')),
    note, local, el('p', 'hint', '扫描完整第一页（含 LSB / Alpha 深扫）；下载到库的作品会再做完整检查。导出的文件在“输出/导出”。'));
  function status() {
    note.textContent = cfg.on ? (active || queue.length ? `扫描中：已完成 ${done}/${total}` : '空闲，新出现的 AI 作品会自动扫描') : '已关闭，只显示已有记录';
    btn.innerHTML = ico + (cfg.on && (active || queue.length) ? `扫描中 ${done}/${total}` : '扫描设置');
  }
  btn.onclick = () => { panel.hidden = !panel.hidden; const r = btn.getBoundingClientRect(); panel.style.cssText = `position:fixed;top:${r.bottom + 6}px;right:${Math.max(10, innerWidth - r.right)}px`; status(); };
  addEventListener('pointerdown', (e) => { if (!panel.hidden && !e.composedPath().some((n) => n === panel || n === btn)) panel.hidden = true; });

  const theme = $('themeBtn');
  if (theme) { theme.className = 'btn btn-outline btn-sm'; const pop = $('appearancePop'); (pop.querySelector('.popover-body') || pop).append(theme); }
  btn.innerHTML = ico + '扫描设置';
  $('settingsBtn').before(btn);
  document.body.append(panel);
  new MutationObserver(refresh).observe(document.body, { childList: true, subtree: true });
  addEventListener('load', () => setTimeout(() => { refresh(); watch().catch(() => {}); }, 1200));

  // 逛逛保留自己的扫描按钮和状态；这里只统一筛选标签的叫法
  const tidyBrowse = () => {
    const w = $('browseWindow');
    if (!w) return;
    w.querySelectorAll('.browse-card button').forEach((b) => { if (b.textContent.trim() === '看大图') b.hidden = true; });  // 点图片就能看大图
    w.querySelectorAll('#browseFilters button').forEach((b) => {
      const t = [...b.childNodes].find((n) => n.nodeType === 3 && n.textContent.trim());
      if (!t) return;
      const v = t.textContent.trim();
      if (v === '有残留') t.textContent = '数据残留';
      else if (v === '无残留') t.textContent = 'AI（无残留）';
    });
  };
  new MutationObserver(tidyBrowse).observe(document.body, { childList: true, subtree: true });
})();

}

/* ═══ center ═══ */
{
/* 下载中心、书签、收藏的作品 */
(() => {
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const btn = (text, fn, cls = '') => { const b = el('button', cls, text); b.type = 'button'; b.onclick = fn; return b; };
  const post = (...a) => window.vxPost(...a);
  const bar = document.querySelector('.tb'), fold = bar.querySelector('.tb-fold');

  // 下拉面板
  const drop = (label, cls, render) => {
    const trigger = btn(label, () => { const open = panel.hidden; document.querySelectorAll('.dd').forEach((d) => { d.hidden = true; }); panel.hidden = !open; if (open) render(true); }, `dd-btn ${cls}`);
    const panel = el('div', 'dd'); panel.hidden = true;
    fold.before(trigger); document.body.append(panel);
    return { trigger, panel };
  };
  addEventListener('pointerdown', (e) => { if (!e.composedPath().some((n) => n.matches?.('.dd,.dd-btn'))) document.querySelectorAll('.dd').forEach((d) => { d.hidden = true; }); });

  // ── 下载中心 ──
  const dlBar = el('i', 'dl-bar');
  const meter = { set value(v) { dlBar.style.transform = `scaleX(${v})`; } };
  const num = el('span', '', '下载');
  let last = null;
  const center = drop('', 'dl-btn', () => paint(true));
  center.trigger.innerHTML = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>';
  center.trigger.append(num, dlBar);
  const names = { running: '下载中', queued: '排队中', paused: '已暂停', done: '完成', error: '失败', cancelled: '已停止' };
  const run = async (body) => { try { last = await post('/api/dl', body); paint(); } catch (e) { window.vxFail(e); } };
  const icon = (path) => `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
  const I = { pause: 'M9 5v14M15 5v14', play: 'M7 5l12 7-12 7z', retry: 'M4 12a8 8 0 1 0 3-6M4 4v5h5', del: 'M6 6l12 12M18 6L6 18', folder: 'M3 6h6l2 2h10v11H3z', edit: 'M4 20h4L19 9l-4-4L4 16z', mark: 'M6 3h12v18l-6-4-6 4z', user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 4-6 8-6s8 2 8 6', grid: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z' };
  const ib = (name, title, fn) => { const b = btn('', fn, 'ib'); b.innerHTML = icon(I[name]); b.title = title; b.setAttribute('aria-label', title); return b; };
  let painted = '';
  function paint(force) {
    if (!last) return;
    const jobs = last.jobs, live = jobs.filter((j) => j.state === 'running' || j.state === 'queued');
    const frac = (j) => (j.total_pages ? j.pages / j.total_pages : j.count ? j.done / j.count : 0);
    const pct = live.length ? live.reduce((n, j) => n + frac(j), 0) / live.length : 0;
    meter.value = pct;
    center.trigger.classList.toggle('busy', live.length > 0);
    num.textContent = live.length ? `${live.length} 个 · ${Math.round(pct * 100)}%` : '下载';
    const sig = JSON.stringify(last);
    if (center.panel.hidden || (!force && sig === painted)) return;
    painted = sig;
    const head = el('header');
    head.append(el('strong', '', '下载任务'), btn('清除已结束', () => run({ action: 'clear' }), 'link'), ib('folder', '打开下载文件夹', () => post('/api/open-output', {})));
    const cards = jobs.slice().reverse().map((j) => {
      const card = el('article', `job ${j.state}`), top = el('div', 'job-top'), pg = el('progress');
      pg.max = 1; pg.value = j.state === 'done' ? 1 : frac(j);
      top.append(el('b', '', `${j.title}${j.count > 1 ? ` 等 ${j.count} 个` : ''}`));
      if (j.state === 'running' || j.state === 'queued') top.append(ib('pause', '暂停', () => run({ action: 'pause', id: j.id })));
      else if (j.state === 'paused') top.append(ib('play', '继续', () => run({ action: 'resume', id: j.id })));
      else if (j.failed || j.state !== 'done') top.append(ib('retry', '重试', () => run({ action: 'retry', id: j.id })));
      top.append(ib('del', '移除任务（保留已下载的图）', () => run({ action: 'delete', id: j.id })));
      const info = [names[j.state] || j.state, j.total_pages ? `${j.pages}/${j.total_pages} 页` : `${j.done}/${j.count}`];
      if (j.state === 'running') info.push(`${(j.speed / 1048576).toFixed(2)} MB/s`);
      if (j.failed) info.push(`失败 ${j.failed}`);
      const foot = el('div', 'job-info');
      foot.append(el('span', '', info.join(' · ')), el('span', '', `${Math.round(pg.value * 100)}%`));
      card.append(top, pg, foot);
      card.oncontextmenu = (e) => window.vxMenu.show(e, [
        [(j.state === 'running' || j.state === 'queued') && { label: '暂停', run: () => run({ action: 'pause', id: j.id }) },
         j.state === 'paused' && { label: '继续', run: () => run({ action: 'resume', id: j.id }) },
         (j.failed || (j.state !== 'done' && j.state !== 'running' && j.state !== 'queued' && j.state !== 'paused')) && { label: '重试', run: () => run({ action: 'retry', id: j.id }) }],
        [{ label: '打开下载文件夹', run: () => post('/api/open-output', {}) }],
        [{ label: '移除任务（保留已下载的图）', danger: true, run: () => run({ action: 'delete', id: j.id }) }],
      ]);
      return card;
    });
    const seg = el('footer'), group = el('div', 'seg');
    seg.append(el('span', '', '同时下载任务'), group);
    for (let i = 1; i <= 5; i++) group.append(btn(String(i), () => run({ action: 'parallel', n: i }), i === last.parallel ? 'on' : ''));
    center.panel.replaceChildren(head, ...(cards.length ? cards : [el('p', 'dd-empty', '现在没有下载任务。在任意页面点“下载”就会出现在这里。')]), seg);
  }
  const poll = async () => {
    // 正在操作下拉框时不重绘
    try { last = await post('/api/dl', {}); paint(); } catch { /* 下次再试 */ }
    setTimeout(poll, 1500);
  };

  // ── 书签与收藏 ──
  const store = async (key, value) => (await post('/api/store', value === undefined ? { key } : { key, value })).value;
let marks = [], favs = { folders: ['默认收藏夹'], items: [], set: { sync: false, restrict: 'public' } };
  const shelf = drop('', 'mk-btn', () => paintMarks());
  shelf.trigger.innerHTML = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 3h12v18l-6-4-6 4z"/></svg>书签';
  const saveMarks = () => store('marks', marks).then(paintMarks);

  function openMark(m, background) {
    let fresh = null;
    const when = new Date(m.time).toLocaleString();
    const p = m.payload;
    const cond = [p.mode, (p.tags || []).join(' '), p.user_id, p.r18_only ? '仅R-18' : p.r18 ? '含R-18' : '非R-18', p.work_type, p.sort, p.min_bookmarks ? `收藏≥${p.min_bookmarks}` : ''].filter(Boolean).join(' · ');
    let refresh = false;
    const reload = () => { window.vxTabs.closeKey(`mark:${m.id}`); openMark(m); };
    window.vxOpenList({
      key: `mark:${m.id}`, title: m.name, data: { id: m.id },
      head: [el('b', '', m.name), el('small', 'hint', `${cond}（保存于 ${when}）`),
        btn('按原条件刷新', async (e) => {
          const node = e.target.closest('dialog');
          refresh = true; node.querySelector('.au-reload').click();
        }, 'btn btn-outline btn-sm'),
        btn('保存', () => { if (fresh) { m.items = fresh; m.time = Date.now(); saveMarks(); reload(); } }, 'btn btn-outline btn-sm'),
        btn('另存为', () => { marks.push({ ...m, id: Date.now(), name: `${m.name} 副本`, items: fresh || m.items }); saveMarks(); }, 'btn btn-outline btn-sm')],
      fetch: async (filter, cursor) => {
        if (!refresh) return { items: m.items };
        const data = await post('/api/preview', { ...p, cursor });
        fresh = (cursor ? fresh || [] : []).concat(data.items || []);
        return data;
      },
    }, background);
  }

  // 能存什么取决于当前标签页
  function savable() {
    const tab = window.vxTabs.current();
    if (tab.key === 'home') {
      const snap = window.vxSnapshot();
      if (!snap.items.length) return null;
      const name = (snap.payload.tags || []).join(' ') || `抓取结果 ${new Date().toLocaleDateString()}`;
      return { label: '收藏本次抓取结果', key: '', mark: { name, items: snap.items, payload: snap.payload } };
    }
    if (tab.key.startsWith('author:')) return { label: `收藏画师「${tab.title}」`, key: tab.key, mark: { name: tab.title, user: tab.data } };
    return null;
  }
  const nameInput = (value, done) => { const i = el('input'); i.value = value; i.placeholder = '输入名称后回车'; i.onkeydown = (e) => { if (e.key === 'Enter' && i.value.trim()) done(i.value.trim()); }; setTimeout(() => i.focus()); return i; };
  const shut = new Set();
  let dirs = [];
  const folders = () => [...new Set([...dirs, ...marks.map((m) => m.folder).filter(Boolean)])];
  const saveDirs = () => { try { localStorage.setItem('vx-dirs', JSON.stringify(dirs)); } catch { /* 忽略 */ } };
  try { dirs = JSON.parse(localStorage.getItem('vx-dirs')) || []; } catch { /* 忽略 */ }
  // 按住拖动：鼠标直接拖，触屏长按后拖
  function draggable(node, m) {
    node.onpointerdown = (e) => {
      if (e.button) return;
      let ghost = null, over = null;
      const x0 = e.clientX, y0 = e.clientY, touch = e.pointerType === 'touch';
      const begin = () => { ghost = el('div', 'bm-ghost', m.name); document.body.append(ghost); node.classList.add('dragging'); };
      const timer = touch ? setTimeout(begin, 350) : 0;
      const move = (ev) => {
        const far = Math.hypot(ev.clientX - x0, ev.clientY - y0) > 6;
        if (!ghost) { if (!touch && far) begin(); else { if (far) end(); return; } }
        ghost.style.cssText = `left:${ev.clientX + 10}px;top:${ev.clientY + 8}px`;
        over?.classList.remove('over');
        over = document.elementFromPoint(ev.clientX, ev.clientY)?.closest('[data-folder]');
        over?.classList.add('over');
      };
      const hold = (ev) => { if (ghost) ev.preventDefault(); };
      const end = () => {
        clearTimeout(timer);
        removeEventListener('pointermove', move); removeEventListener('pointerup', end); removeEventListener('pointercancel', end); removeEventListener('touchmove', hold);
        if (!ghost) return;
        ghost.remove(); ghost = null; node.classList.remove('dragging');
        node.dataset.moved = '1'; setTimeout(() => delete node.dataset.moved);
        if (over) { m.folder = over.dataset.folder; saveMarks(); }
      };
      addEventListener('pointermove', move); addEventListener('pointerup', end); addEventListener('pointercancel', end); addEventListener('touchmove', hold, { passive: false });
    };
  }
  function paintMarks() {
    const now = savable(), head = el('header'), list = el('div', 'bm-list');
    head.dataset.folder = '';
    const saved = now?.key && marks.some((m) => m.user && `author:${m.user.id}` === now.key);
    const add = btn(saved ? '已在书签中' : '＋ 加入书签', () => { marks.push({ id: Date.now(), time: Date.now(), folder: '', ...now.mark }); saveMarks(); }, 'txt');
    add.disabled = !now || saved;
    add.title = saved ? '当前页已经在书签里' : now ? now.label : '主页没有抓取结果、或当前页不支持加书签';
    const newDir = ib('folder', '新建文件夹', () => list.prepend(nameInput('', (n) => { if (!folders().includes(n)) dirs.push(n); saveDirs(); paintMarks(); })));
    head.append(el('strong', '', '书签'), add, newDir);
    const rename = (label, done) => (e) => e.target.closest('.bm').replaceWith(nameInput(label, done));
    const row = (m) => {
      const r = el('div', 'bm'), open = btn('', () => { if (r.dataset.moved) return; shelf.panel.hidden = true; m.user ? window.vxOpenAuthor(m.user) : openMark(m); }, 'bm-open');
      const pic = m.user?.avatar || m.items?.[0]?.thumb_url;
      if (pic) { const img = el('img', 'bm-pic'); img.src = pic; img.alt = ''; open.append(img); } else open.innerHTML = icon(I[m.user ? 'user' : 'grid']);
      const text = el('span'); text.append(m.name);
      text.append(el('em', '', m.user ? '画师' : `${(m.items || []).length} 个作品 · ${new Date(m.time).toLocaleDateString('zh-CN')}`));
      open.append(text);
      r.append(open, ib('edit', '改名', rename(m.name, (n) => { m.name = n; saveMarks(); })), ib('del', '删除书签', () => { marks = marks.filter((x) => x !== m); saveMarks(); }));
      draggable(r, m);
      r.oncontextmenu = (e) => window.vxMenu.show(e, [
        [{ label: '打开', run: () => open.click() }, { label: '改名', run: () => rename(m.name, (n) => { m.name = n; saveMarks(); })({ target: r }) }],
        [...folders().filter((f) => f !== (m.folder || '')).map((f) => ({ label: `移到「${f}」`, run: () => { m.folder = f; saveMarks(); } })),
         m.folder && { label: '移到最外层', run: () => { m.folder = ''; saveMarks(); } }],
        [{ label: '删除书签', danger: true, run: () => { marks = marks.filter((x) => x !== m); saveMarks(); } }],
      ]);
      return r;
    };
    list.append(...folders().map((f) => {
      const box = el('div', 'bm-dir'), r = el('div', 'bm'), closed = shut.has(f);
      box.dataset.folder = f;
      const open = btn('', () => { shut[closed ? 'delete' : 'add'](f); paintMarks(); }, 'bm-open');
      open.innerHTML = icon('M6 9l6 6 6-6').replace('<svg ', `<svg class="bm-chev${closed ? ' shut' : ''}" `) + icon(I.folder); open.append(el('span', '', f), el('small', '', String(marks.filter((m) => m.folder === f).length)));
      r.append(open,
        ib('edit', '改名', rename(f, (n) => { marks.forEach((m) => { if (m.folder === f) m.folder = n; }); dirs = dirs.map((d) => (d === f ? n : d)); if (!dirs.includes(n)) dirs.push(n); saveDirs(); saveMarks(); })),
        ib('del', '删除文件夹（里面的书签移到外层）', () => { marks.forEach((m) => { if (m.folder === f) m.folder = ''; }); dirs = dirs.filter((d) => d !== f); saveDirs(); saveMarks(); }));
      r.oncontextmenu = (e) => window.vxMenu.show(e, [
        [{ label: closed ? '展开' : '收起', run: () => open.click() }, { label: '改名', run: () => rename(f, (n) => { marks.forEach((m) => { if (m.folder === f) m.folder = n; }); dirs = dirs.map((d) => (d === f ? n : d)); if (!dirs.includes(n)) dirs.push(n); saveDirs(); saveMarks(); })({ target: r }) }],
        [{ label: '删除文件夹（书签移到外层）', danger: true, run: () => { marks.forEach((m) => { if (m.folder === f) m.folder = ''; }); dirs = dirs.filter((d) => d !== f); saveDirs(); saveMarks(); } }],
      ]);
      box.append(r, ...(closed ? [] : marks.filter((m) => m.folder === f).map(row)));
      return box;
    }));
    const root = el('div', 'bm-root'); root.dataset.folder = '';
    root.append(...marks.filter((m) => !m.folder).map(row));
    list.append(root);
    shelf.panel.replaceChildren(head, ...(now ? [] : [el('p', 'dd-empty hint-line', '在主页有抓取结果时，或在画师页里，可以加入书签。')]), list, ...(!marks.length && !dirs.length ? [el('p', 'dd-empty', '还没有书签')] : []));
  }
  const saveFavs = () => store('favs', favs);
  const pbm = (body) => post('/api/pbm', body);
  const syncRestrict = () => favs.set.restrict === 'private' ? 'private' : 'public';
  const favSleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const isRateLimitError = (e) => /429|Rate Limit|限流/i.test(String(e?.message || e));
  async function toPixiv(x, on, restrict = syncRestrict()) {
    if (on) await post('/api/bookmark', { id: x.id, restrict });
    else await pbm({ action: 'remove', id: x.id });
    x.pixiv = on;
    if (on) x.pixivRestrict = restrict;
  }
  window.vxFav = async (item, folder = favs.folders[0]) => {
    if (favs.items.some((x) => x.id === item.id)) return;
    const x = { ...item, folder, added: Date.now() };
    favs.items.push(x);
    await saveFavs();
    // 本机收藏已经存好；同步和扫描按设置追加
    if (favs.set.sync) await toPixiv(x, true);
    await saveFavs();
  };
  const view = { q: '', folder: '', author: '', type: '', r18: '', ai: '', src: '', sort: 'new' };
  let favTab = null;
  function filterBar() {
    const bar = el('div', 'fv-bar'), body = el('div', 'fv-filters');
    const again = () => favTab.reload();
    const select = (key, options) => { const s = el('select'); options.forEach(([v, t]) => s.add(new Option(t, v, false, v === view[key]))); s.onchange = () => { view[key] = s.value; again(); }; return s; };
    const q = el('input'); q.type = 'search'; q.placeholder = '搜索标题 / ID / 标签 / 作者'; q.value = view.q;
    q.oninput = () => { view.q = q.value.trim().toLowerCase(); again(); };
    const authors = [...new Set(favs.items.map((x) => x.author?.name).filter(Boolean))];
    body.append(select('author', [['', '全部作者'], ...authors.map((a) => [a, a])]),
      select('type', [['', '全部类型'], ['illust', '插画'], ['manga', '漫画']]),
      select('r18', [['', 'R-18 全部'], ['0', '非 R-18'], ['1', '仅 R-18']]),
      select('ai', [['', '状态不限'], ['1', '非 AI'], ['2', 'AI（无残留）'], ['3', '数据残留']]),
      select('src', [['', 'P站状态不限'], ['1', '已在P站收藏'], ['0', '仅本机']]),
      select('sort', [['new', '最近收藏'], ['old', '最早收藏'], ['title', '按标题']]));
    const fold = btn('收起筛选', () => { body.hidden = !body.hidden; fold.textContent = body.hidden ? '展开筛选' : '收起筛选'; }, 'btn btn-quiet btn-sm');
    bar.append(q, fold, body);
    return bar;
  }
  function filtered() {
    const list = favs.items.filter((x) => (!view.folder || x.folder === view.folder)
      && (!view.q || `${x.title} ${x.id} ${x.author?.name} ${(x.tags || []).join(' ')}`.toLowerCase().includes(view.q))
      && (!view.author || x.author?.name === view.author) && (!view.type || x.type === view.type)
      && (!view.r18 || String(x.x_restrict ? 1 : 0) === view.r18)
      && (!view.ai || window.vxState(x) === view.ai) && (!view.src || String(x.pixiv ? 1 : 0) === view.src));
    return list.sort((a, b) => (view.sort === 'title' ? String(a.title).localeCompare(b.title) : (view.sort === 'old' ? 1 : -1) * ((a.added || 0) - (b.added || 0))));
  }
  function openFavs() {
    const chips = el('div', 'au-row'), panel = el('dialog', 'fv-set');
    const again = () => { paintChips(); return saveFavs().then(() => favTab.reload()); };
    const paintChips = () => {
      chips.replaceChildren(...['', ...favs.folders].map((f) => btn(`${f || '全部收藏'} ${favs.items.filter((x) => !f || x.folder === f).length}`, () => { view.folder = f; paintChips(); favTab.reload(); }, `btn btn-sm ${f === view.folder ? 'btn-primary' : 'btn-outline'}`)),
        btn('＋ 收藏夹', (e) => e.target.replaceWith(nameInput('', (n) => { if (!favs.folders.includes(n)) favs.folders.push(n); view.folder = n; again(); })), 'btn btn-quiet btn-sm'),
        btn('⚙ 设置', () => { document.body.append(panel); panel.showModal(); }, 'btn btn-quiet btn-sm'));
    };
    const check = (key, title, note) => { const l = el('label'), c = el('input'); c.type = 'checkbox'; c.checked = !!favs.set[key]; c.onchange = () => { favs.set[key] = c.checked; saveFavs(); }; const t = el('span'); t.append(el('b', '', title), el('small', '', note)); l.append(c, t); return l; };
    const importer = btn('从P站导入收藏', async () => {
      try {
        let added = 0;
        if (!favs.folders.includes('P站收藏')) favs.folders.push('P站收藏');
        for (const restrict of ['public', 'private']) {
          let next = '';
          for (let page = 0; page < 10; page++) {
            importer.textContent = `导入${restrict === 'private' ? '私密' : '公开'}收藏中，已新增 ${added}`;
            const data = await pbm({ next, restrict });
            for (const item of data.items) {
              const old = favs.items.find((x) => x.id === item.id);
              if (old) { old.pixiv = true; old.pixivRestrict = restrict; }
              else {
                favs.items.push({ ...item, folder: 'P站收藏', pixiv: true, pixivRestrict: restrict, added: Date.now() });
                added++;
              }
            }
            next = data.next; if (!next) break;
          }
        }
        importer.textContent = `导入完成（含私密），新增 ${added}`; again();
      } catch (e) { importer.textContent = '导入失败，点此重试'; window.vxFail(e); }
    }, 'btn btn-outline btn-sm');
    panel.onclick = (e) => { if (e.target === panel) panel.close(); };
    const syncMode = el('select', 'fv-restrict');
    syncMode.add(new Option('公开（P站收藏夹可见）', 'public'));
    syncMode.add(new Option('私密（仅自己可见）', 'private'));
    syncMode.value = syncRestrict();
    syncMode.onchange = () => { favs.set.restrict = syncMode.value; saveFavs(); };
    const syncModeRow = el('label', 'fv-sync-mode');
    syncModeRow.append(el('span', '', '同步方式'), syncMode);
    const clearPixivSync = btn('一键删除P站同步', async (button) => {
      const synced = favs.items.filter((x) => x.pixiv);
      if (!synced.length) {
        window.vxToast?.(`本机没有标记为已同步到 P 站的作品（P 站收藏 0 条）；本机 ${favs.items.length} 条收藏都还在，「P站收藏」只是本地文件夹名。`);
        return;
      }
      if (!confirm(`将从 P 站删除这 ${synced.length} 个收藏（公开和私密都删），本机收藏和「P站收藏」文件夹会保留。\n删除后可以用「从本机恢复P站收藏」补回（已被 P 站删除的作品无法恢复）。\n\n确定继续吗？`)) return;
      button.disabled = true;
      let done = 0, failed = 0, rateLimited = false;
      try {
        for (const x of synced) {
          try { await toPixiv(x, false); done += 1; }
          catch (e) {
            failed += 1;
            if (isRateLimitError(e)) { rateLimited = true; break; }
          }
          button.textContent = `删除P站同步中 ${done + failed}/${synced.length}`;
          if ((done + failed) % 5 === 0) await saveFavs();
          await favSleep(350);
        }
        await saveFavs(); paintChips(); favTab.reload();
        if (rateLimited) {
          button.textContent = `Pixiv 限流：已删 ${done} 个，剩余 ${synced.length - done} 个`;
          window.vxToast?.(`Pixiv 限流了：已删除 ${done} 个，剩余 ${synced.length - done} 个。请等几分钟后再点一次。`, 'error');
        } else if (failed) {
          button.textContent = `删除完成：成功 ${done}，失败 ${failed}`;
          window.vxFail?.(new Error(`有 ${failed} 个作品没有删成功`));
        } else {
          button.textContent = `已删除P站同步 ${done} 个`;
          window.vxToast?.(`已删除 ${done} 个P站同步；本机收藏和「P站收藏」文件夹都还在`);
        }
      } finally {
        button.disabled = false;
      }
    }, 'btn btn-outline btn-sm fv-clear-sync');
    const restorePixiv = btn('从本机恢复P站收藏', async (button) => {
      if (!confirm('会按本机收藏里记录的公开 / 私密方式，把 P 站上已经不存在的作品重新收藏。继续吗？')) return;
      button.disabled = true;
      let done = 0, failed = 0, skipped = 0, rateLimited = false;
      try {
        const present = new Map();
        for (const restrict of ['public', 'private']) {
          let next = '';
          for (let page = 0; page < 20; page++) {
            const data = await pbm({ restrict, next });
            for (const item of data.items || []) present.set(item.id, restrict);
            next = data.next; if (!next) break;
          }
        }
        for (const x of favs.items) {
          if (present.has(x.id)) {
            x.pixiv = true;
            x.pixivRestrict = present.get(x.id);
            skipped += 1;
            continue;
          }
          const restrict = x.pixivRestrict === 'private' ? 'private' : x.pixivRestrict === 'public' ? 'public' : syncRestrict();
          try {
            await post('/api/bookmark', { id: x.id, restrict });
            x.pixiv = true; x.pixivRestrict = restrict; done += 1;
          } catch (e) {
            failed += 1;
            if (isRateLimitError(e)) { rateLimited = true; break; }
          }
          button.textContent = `恢复P站收藏中：成功 ${done}，失败 ${failed}`;
          if ((done + failed) % 5 === 0) await saveFavs();
          await favSleep(350);
        }
        await saveFavs(); paintChips(); favTab.reload();
        if (rateLimited) {
          button.textContent = `Pixiv 限流：已补回 ${done} 个，失败 ${failed} 个`;
          window.vxToast?.(`Pixiv 限流了：已补回 ${done} 个，剩余可稍后再点一次。`, 'error');
        } else {
          button.textContent = `恢复完成：补回 ${done} 个${failed ? `，失败 ${failed}` : ''}`;
          window.vxToast?.(`已补回 ${done} 个P站收藏，已有 ${skipped} 个`);
        }
      } catch (e) {
        button.textContent = '恢复失败，点此重试';
        window.vxFail?.(e);
      } finally {
        button.disabled = false;
      }
    }, 'btn btn-outline btn-sm fv-restore-sync');
    panel.append(el('strong', '', '收藏设置'), btn('完成', () => panel.close(), 'btn btn-primary btn-sm fv-ok'),check('sync', '自动同步到P站', '开启后按下面的方式同步（公开 / 私密）；移除时同时取消。关闭后只改本机。'),
      syncModeRow, clearPixivSync, restorePixiv, importer, el('small', '', '从 P 站导入会同时读取公开和私密收藏；只新增和标记，不删除任何本地收藏。删除P站同步只取消 P 站收藏，本机收藏和「P站收藏」文件夹都会保留。'));
    const each = (fn) => async (list, reload) => { for (const x of list) await fn(x); await saveFavs(); paintChips(); reload(); };
    const deletePixivBatch = async (list, reload) => {
      const targets = list.filter((x) => x.pixiv);
      if (!targets.length) throw new Error('选中的作品没有在 P 站收藏');
      if (!confirm(`将从 P 站删除选中的 ${targets.length} 个收藏（公开 / 私密都会删），本机收藏和「P站收藏」文件夹会保留。\n删除后可在收藏设置里用「从本机恢复P站收藏」补回（已被 P 站删除的作品无法恢复）。\n\n确定继续吗？`)) return '已取消';
      let done = 0, failed = 0, rateLimited = false;
      for (const x of targets) {
        try { await toPixiv(x, false); done += 1; }
        catch (e) {
          failed += 1;
          if (isRateLimitError(e)) { rateLimited = true; break; }
        }
        if ((done + failed) % 5 === 0) await saveFavs();
        await favSleep(350);
      }
      await saveFavs(); paintChips(); reload();
      if (rateLimited) {
        window.vxToast?.(`Pixiv 限流了：已删除 ${done} 个，剩余 ${targets.length - done} 个。请等几分钟后再点一次。`, 'error');
        return `限流：已删 ${done}，剩 ${targets.length - done}`;
      }
      if (failed) {
        window.vxToast?.(`已删除 ${done} 个，失败 ${failed} 个`, 'error');
        return `已删除 ${done} 个，失败 ${failed} 个`;
      }
      window.vxToast?.(`已删除 ${done} 个P站同步；本机收藏和「P站收藏」文件夹都还在`);
      return `已删除 ${done} 个P站同步`;
    };
    const move = el('select', 'fv-move');
    paintChips();
    const head = [chips];
    const favMenu = (sel, reload) => {
      const s = sel.length > 1 ? `（${sel.length}）` : '';
      return [
        favs.folders.map((f) => ({ label: `移到「${f}」${s}`, disabled: sel.every((x) => x.folder === f), run: () => each((x) => { x.folder = f; })(sel, reload) })),
        [{ label: `同步到 P 站（公开）${s}`, run: () => each((x) => toPixiv(x, true, 'public'))(sel, reload) },
         { label: `同步到 P 站（私密）${s}`, run: () => each((x) => toPixiv(x, true, 'private'))(sel, reload) },
         { label: `删除P站同步${s}`, disabled: !sel.some((x) => x.pixiv), run: () => deletePixivBatch(sel, reload) }],
        [{ label: `移除收藏${s}`, danger: true, run: () => each(async (x) => { if (favs.set.sync && x.pixiv) await toPixiv(x, false); favs.items = favs.items.filter((y) => y !== x); })(sel, reload) }],
      ];
    };
    favTab = window.vxOpenList({
      menu: favMenu,
      key: 'favs', title: '收藏的作品', data: {}, local: true, head, bar: filterBar(), extra: [move], saved: saveFavs,
      actions: [
        ['移到收藏夹', async (list, reload) => { if (!move.value) throw new Error('先在左边选目标收藏夹'); await each((x) => { x.folder = move.value; })(list, reload); }],
        ['复制到导出', async (list, reload) => {
          let r = await post('/api/export', { ids: list.map((x) => x.id) });
          if (r.missing.length && confirm(`有 ${r.missing.length} 个还没下载，先下载到库再导出吗？`)) {
            const d = await post('/api/download', { items: list.filter((x) => r.missing.includes(x.id)) });
            for (let i = 0; i < 300 && d.job_id; i++) { await new Promise((ok) => setTimeout(ok, 2000)); const q = await post('/api/dl', {}); if (!q.jobs.some((j) => j.id === d.job_id && ['running', 'queued', 'paused'].includes(j.state))) break; }
            r = await post('/api/export', { ids: list.map((x) => x.id) });
          }
          return `已复制 ${r.copied} 张，跳过 ${r.skipped} 张${r.missing.length ? `，未下载 ${r.missing.length} 个` : ''}`;
        }],
        ['同步到P站（公开）', each((x) => toPixiv(x, true, 'public'))],
        ['同步到P站（私密）', each((x) => toPixiv(x, true, 'private'))],
        ['删除P站同步', deletePixivBatch],
        ['移除收藏', each(async (x) => { if (favs.set.sync && x.pixiv) await toPixiv(x, false); favs.items = favs.items.filter((y) => y !== x); })],
      ],
      fetch: async () => { await window.vxMemoLoad(favs.items.map((x) => x.id)); return { items: filtered() }; },
    });
    const fill = () => move.replaceChildren(new Option('目标收藏夹…', ''), ...favs.folders.map((f) => new Option(f, f)));
    fill(); move.onfocus = fill;
  }
  window.vxOpenFavs = openFavs;
  window.vxReopen = (entry) => {
    if (entry.key === 'favs') openFavs();
    const m = marks.find((x) => `mark:${x.id}` === entry.key);
    if (m) openMark(m);
  };

  Promise.all([store('marks'), store('favs')]).then(([a, b]) => {
    marks = a || [];
    favs = { set: {}, ...(b || favs) };
    favs.set = { sync: false, restrict: 'public', ...(favs.set || {}) };
    poll();
  });

  // 看图界面里的收藏按钮（下载库的作品也能加进来）
  addEventListener('vx-work', ({ detail }) => {
    const head = document.getElementById(detail.box)?.querySelector('.library-viewer-head');
    if (!head) return;
    head.querySelector('.vx-fav')?.remove();
    const b = btn('☆ 收藏', async () => {
      const data = await post('/api/lookup', { ids: [detail.id] });
      if (data.items?.[0]) { await window.vxFav(data.items[0]); b.textContent = '★ 已收藏'; } else b.textContent = '收藏失败';
    }, 'btn btn-outline btn-sm vx-fav');
    head.lastElementChild.before(b);
  });
})();

}

/* ═══ topbar ═══ */
{
  // 顶栏统一：设置、线路测试、输入文件夹和外观、扫描设置一样，都在按钮下面展开，不再弹出带遮罩的窗口
  const $ = (id) => document.getElementById(id);
  const PANELS = { settingsBtn: 'appSettings', networkBtn: 'settingsDialog', inspectLocalBtn: 'inputDialog' };
  const dialogs = Object.values(PANELS).map($).filter(Boolean);
  const closeFloating = (keep) => {
    dialogs.forEach((d) => { if (d !== keep && d.open) d.close(); });
    document.querySelectorAll('.dd').forEach((n) => { if (n !== keep) n.hidden = true; });
    const pop = $('appearancePop');
    if (pop && pop !== keep) pop.hidden = true;
  };
  const place = (d, btn) => {
    const r = btn.getBoundingClientRect(), w = Math.min(520, innerWidth - 20);
    d.style.cssText = `top:${r.bottom + 8}px;width:${w}px;left:${Math.max(10, Math.min(innerWidth - w - 10, r.right - w))}px;max-height:${innerHeight - r.bottom - 24}px`;
  };
  for (const [btnId, dlgId] of Object.entries(PANELS)) {
    const btn = $(btnId), d = $(dlgId);
    if (!btn || !d) continue;
    d.classList.add('top-panel');
    d.showModal = () => { closeFloating(d); d.show(); place(d, btn); };
    // 再点一次按钮就收起
    btn.addEventListener('click', (e) => { if (d.open) { e.stopImmediatePropagation(); d.close(); } else closeFloating(d); }, true);
  }
  // 点到面板外面、按 Esc 都收起（弹出的确认窗口、取密钥窗口不算“外面”）
  document.addEventListener('pointerdown', (e) => {
    if (document.querySelector('dialog:modal')) return;
    dialogs.forEach((d) => { if (d.open && !d.contains(e.target) && !e.target.closest('.topbar')) d.close(); });
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !document.querySelector('dialog:modal')) closeFloating(); });
  // 外观、扫描设置、书签、下载中心打开时，也先收起其它面板
  document.querySelector('.topbar')?.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && !PANELS[b.id]) dialogs.forEach((d) => d.open && d.close()); }, true);
  addEventListener('resize', () => dialogs.forEach((d) => { const b = $(Object.keys(PANELS).find((k) => PANELS[k] === d.id)); if (d.open && b) place(d, b); }));
}

/* ═══ appearance-merge ═══ */
{
  // 面板透明度和按钮透明度合成一根“透明度”滑杆（按钮跟着走在 app.js 里处理）
  const card = document.getElementById('cardAlpha'), btn = document.getElementById('btnAlpha');
  if (card && btn) {
    btn.closest('label').hidden = true;
    const title = card.closest('label').querySelector('span');
    if (title && title.firstChild) title.firstChild.textContent = '透明度 ';
  }
}

/* ═══ float-mask ═══ */
{
  // 遮罩模糊也管下拉面板：任何下拉面板或顶栏面板打开时，把背后的页面糊掉（顶栏和标签栏保持清晰）
  const mask = document.createElement('div');
  mask.className = 'float-mask';
  document.body.append(mask);
  const sel = '.dd:not([hidden]), #appearancePop:not([hidden]), dialog.top-panel[open]';
  const update = () => document.body.classList.toggle('has-float', !!document.querySelector(sel));
  new MutationObserver(update).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['hidden', 'open'], childList: true });
}

/* ═══ panel-expand ═══ */
{
  // 顶栏面板加“展开”键：占满整个工作区
  for (const id of ['appSettings', 'settingsDialog', 'inputDialog']) {
    const d = document.getElementById(id);
    const close = d && d.querySelector('.key-dialog-head .icon-btn');
    if (!close) continue;
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'icon-btn panel-expand'; b.title = '展开占满'; b.setAttribute('aria-label', '展开占满');
    b.innerHTML = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>';
    b.onclick = () => { const on = d.classList.toggle('is-max'); b.title = on ? '还原' : '展开占满'; };
    const wrap = document.createElement('span');
    wrap.className = 'panel-actions';
    close.before(wrap);
    wrap.append(b, close);
    d.addEventListener('close', () => { d.classList.remove('is-max'); b.title = '展开占满'; });
  }
}

/* ═══ topbar-entries ═══ */
{
  // 顶栏统一入口：逛逛、下载库、收藏 并列
  const lib = document.getElementById('libraryBtn');
  if (lib) {
    const make = (label, path, fn) => {
      const b = document.createElement('button');
    // 注意：逛逛窗口里已有一个「回到顶部」按钮用 browseTopBtn，顶栏入口必须另起一个 id，
    // 否则 getElementById 会拿到顶栏按钮，滚动时把它隐藏掉。
    b.type = 'button'; b.className = lib.className; b.id = label === '逛逛' ? 'browseTopEntryBtn' : 'favTopBtn';
      b.innerHTML = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg> ${label}`;
      b.onclick = fn;
      return b;
    };
    lib.before(make('逛逛', 'M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z', () => window.vxOpenBrowse?.()));
    lib.after(make('收藏', 'M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.6-7 10-7 10z', () => window.vxOpenFavs?.()));
  }
}

/* ═══ library-autoload ═══ */
{
  // 下载库：滚到底自动继续加载（原来要手动点“加载更多”）
  const more = document.getElementById('libMore');
  if (more) {
    let busy = false;
    const visible = () => !more.hidden && !more.disabled && more.getClientRects().length > 0 && more.getBoundingClientRect().top < innerHeight + 240;
    const tick = async () => {
      if (busy || !visible()) return;
      busy = true;
      more.click();
      await new Promise((r) => setTimeout(r, 450));
      busy = false;
      tick();
    };
    new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) tick(); }, { rootMargin: '240px' }).observe(more);
  }
}

/* ═══ first-run ═══ */
{
  // 没连接账号时，主页的空状态变成“先连接账号”
  const empty = document.getElementById('emptyState');
  if (empty) {
    const original = empty.innerHTML;
    let shown = null;
    const render = (connected) => {
      if (shown === connected) return;
      shown = connected;
      if (connected) { empty.innerHTML = original; return; }
      empty.innerHTML = `<div class="first-run"><h3>先连接 Pixiv 账号</h3>
        <p>连接后才能搜索和下载。点下面的按钮会打开 Pixiv 登录窗口，登录完成后自动连接，不需要手动复制任何内容。</p>
        <div class="first-run-actions"><button type="button" class="btn btn-primary" data-act="login">登录并连接</button>
        <button type="button" class="btn btn-outline" data-act="token">我已经有 refresh_token</button></div></div>`;
      empty.querySelector('[data-act=login]').onclick = () => document.getElementById('extractKeyBtn')?.click();
      empty.querySelector('[data-act=token]').onclick = () => document.getElementById('settingsBtn')?.click();
    };
    const poll = async () => {
      try { render(!!(await (await fetch('/api/config')).json()).user); } catch { /* 下次再试 */ }
      setTimeout(poll, 3000);
    };
    addEventListener('load', () => setTimeout(poll, 800));
  }
}

/* ═══ context-menu ═══ */
{
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  let box = null;
  const close = () => { box?.remove(); box = null; };
  const items = () => [...(box?.querySelectorAll('button:not(:disabled)') || [])];
  // groups：[[{label, run, danger, disabled}], ...]，空项会被忽略，组与组之间自动加分隔线
  window.vxMenu = {
    close,
    show(e, groups) {
      e.preventDefault();
      close();
      const real = groups.map((g) => (g || []).filter(Boolean)).filter((g) => g.length);
      if (!real.length) return;
      box = el('div', 'vx-ctx');
      box.setAttribute('role', 'menu');
      real.forEach((g, i) => {
        if (i) box.append(el('hr'));
        g.forEach((it) => {
          const b = el('button', it.danger ? 'danger' : '', it.label);
          b.type = 'button'; b.setAttribute('role', 'menuitem'); b.disabled = !!it.disabled;
          b.onclick = async () => { close(); try { await it.run?.(); } catch (err) { window.vxFail?.(err); } };
          box.append(b);
        });
      });
      document.body.append(box);
      const r = box.getBoundingClientRect();
      box.style.left = `${Math.max(8, Math.min(e.clientX, innerWidth - r.width - 8))}px`;
      box.style.top = `${Math.max(8, Math.min(e.clientY, innerHeight - r.height - 8))}px`;
    },
  };
  document.addEventListener('pointerdown', (e) => { if (box && !box.contains(e.target)) close(); }, true);
  document.addEventListener('keydown', (e) => {
    if (!box) return;
    if (e.key === 'Escape') { e.stopPropagation(); close(); return; }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const list = items(), at = list.indexOf(document.activeElement);
      list[(at + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length]?.focus();
    }
  }, true);
  addEventListener('resize', close);
  addEventListener('blur', close);
  // 只在用户主动滚动时关闭；页面自己的滚动（动画、布局变化）不应把菜单关掉
  for (const type of ['wheel', 'touchmove']) document.addEventListener(type, (e) => { if (box && !box.contains(e.target)) close(); }, { passive: true, capture: true });

  const toast = (m, t) => window.vxToast?.(m, t);
  const copy = (text, what) => navigator.clipboard.writeText(text).then(() => toast(`已复制${what}`), () => toast('复制失败，请手动选择文字', 'error'));
  const post = (...a) => window.vxPost(...a);
  const url = (id) => `https://www.pixiv.net/artworks/${id}`;

  // 作品的通用菜单：画师页、收藏页等共用（items 是一个或多个作品）
  window.vxItemMenu = (list, o = {}) => {
    const one = list.length === 1 ? list[0] : null, n = list.length, s = n > 1 ? `（${n}）` : '';
    const ids = list.map((x) => x.id);
    const open = [
      one && { label: '看图', run: () => dispatchEvent(new CustomEvent('vx-open', { detail: one })) },
      one?.author?.id && { label: '查看作者', run: () => window.vxOpenAuthorById?.(one.author.id) },
    ];
    const get = [
      { label: `下载到库${s}`, run: async () => { const r = await post('/api/download', { items: list }); toast(r.new ? `已加入下载 ${r.new} 个${r.already ? `，已在库 ${r.already}` : ''}` : `没有新作品：已在库 ${r.already}，队列中 ${r.queued}`); } },
      { label: `复制到导出${s}`, run: async () => { const r = await post('/api/export', { ids }); toast(`已复制 ${r.copied} 张，跳过 ${r.skipped} 张${r.missing.length ? `，${r.missing.length} 个还没下载` : ''}`); } },
    ];
    const collect = o.extra || [[
      o.local ? null : { label: `加入收藏${s}`, run: async () => { for (const x of list) await window.vxFav(x); toast(`已收藏 ${n} 个`); } },
      { label: `收藏到 P 站${s}`, run: async () => { for (const x of list) await post('/api/bookmark', { id: x.id }); toast(`已在 P 站收藏 ${n} 个`); } },
      one?.author?.id && { label: '关注作者', run: async () => { await post('/api/user/follow', { user_id: one.author.id }); toast('已关注'); } },
    ]];
    const copyG = [
      one && { label: '在 Pixiv 打开', run: () => window.open(url(one.id), '_blank', 'noopener') },
      one && { label: '复制链接', run: () => copy(url(one.id), '链接') },
      { label: `复制 ID${s}`, run: () => copy(ids.join('\n'), ' ID') },
      one?.tags?.length && { label: '复制标签', run: () => copy(one.tags.join(' '), '标签') },
    ];
    return [open, get, ...collect, copyG];
  };

  // 下载库作品卡
  const lib = document.getElementById('libraryDialog');
  lib?.addEventListener('contextmenu', (e) => {
    const card = e.target.closest('.library-card');
    if (!card) return;
    const idOf = (c) => Number(((c.dataset.dir || '').match(/\d{5,}/) || [])[0]);
    const picked = lib.classList.contains('picking') && card.classList.contains('is-selected') ? [...lib.querySelectorAll('.library-card.is-selected')] : [card];
    const ids = picked.map(idOf).filter(Boolean), one = picked.length === 1 ? card : null;
    const s = ids.length > 1 ? `（${ids.length}）` : '';
    window.vxMenu.show(e, [
      [one && { label: '看图', run: () => one.querySelector('.library-card-cover')?.click() },
       one && { label: '打开作品文件夹', run: () => post('/api/open-output', { subdir: one.dataset.dir }) }],
      [{ label: `复制到导出${s}`, run: async () => { const r = await post('/api/export', { ids }); toast(`已复制 ${r.copied} 张，跳过 ${r.skipped} 张`); } },
       { label: `加入收藏${s}`, run: async () => { const d = await post('/api/lookup', { ids }); for (const x of d.items || []) await window.vxFav(x); toast(`已收藏 ${(d.items || []).length} 个`); } }],
      [one && { label: '在 Pixiv 打开', run: () => window.open(url(ids[0]), '_blank', 'noopener') },
       one && { label: '复制链接', run: () => copy(url(ids[0]), '链接') },
       { label: `复制 ID${s}`, run: () => copy(ids.join('\n'), ' ID') }],
    ]);
  });
}

/* ═══ filter-popover ═══ */
{
  /* 筛选条件从左侧栏挪到顶栏「筛选」浮层；扫描状态和相关推荐按钮留在左栏。 */
  const block = document.getElementById('filterBlock');
  const settingsBtn = document.getElementById('settingsBtn');
  if (block && settingsBtn && !document.querySelector('.filter-top-btn')) {
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.id = 'filterTopBtn';
    trigger.className = 'btn btn-quiet dd-btn filter-top-btn';
    trigger.setAttribute('aria-expanded', 'false');
    trigger.innerHTML = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 5h18M7 12h10M11 19h2"/></svg><span>筛选</span>';

    const panel = document.createElement('div');
    panel.className = 'dd filter-dd';
    panel.hidden = true;
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-label', '筛选与下载');
    const header = document.createElement('header');
    const title = document.createElement('strong');
    title.textContent = '筛选与下载';
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'txt';
    close.textContent = '关闭';
    header.append(title, close);

    const actions = block.querySelector('.actions');
    if (actions) {
      const statusBlock = document.createElement('section');
      statusBlock.className = 'block filter-status-block';
      const statusHead = document.createElement('div');
      statusHead.className = 'block-head';
      const statusTitle = document.createElement('h2');
      statusTitle.textContent = '扫描与进度';
      statusHead.append(statusTitle);
      statusBlock.append(statusHead, actions);
      block.parentNode.insertBefore(statusBlock, block);
    }

    panel.append(header, block);
    document.body.append(panel);
    const scanSettingsBtn = [...document.querySelectorAll('.topbar button')]
      .find((b) => b.textContent.trim() === '扫描设置');
    (scanSettingsBtn || settingsBtn).before(trigger);

    const body = document.getElementById('filterBody');
    const place = () => {
      const r = trigger.getBoundingClientRect();
      const w = Math.min(460, innerWidth - 20);
      panel.style.width = `${w}px`;
      panel.style.left = `${Math.max(10, Math.min(innerWidth - w - 10, r.left))}px`;
      panel.style.right = 'auto';
      panel.style.top = `${Math.min(innerHeight - 120, r.bottom + 8)}px`;
      panel.style.maxHeight = `${Math.max(220, innerHeight - r.bottom - 24)}px`;
    };
    const open = () => {
      document.querySelectorAll('.dd').forEach((d) => { if (d !== panel) d.hidden = true; });
      const pop = document.getElementById('appearancePop');
      if (pop) pop.hidden = true;
      if (body) body.hidden = false;
      panel.hidden = false;
      trigger.setAttribute('aria-expanded', 'true');
      place();
    };
    const closePanel = () => {
      panel.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
    };
    trigger.addEventListener('click', () => { if (panel.hidden) open(); else closePanel(); });
    close.addEventListener('click', closePanel);
    addEventListener('resize', () => { if (!panel.hidden) place(); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !panel.hidden) {
        e.stopPropagation();
        closePanel();
        trigger.focus();
      }
    });
  }
}

/* ═══ hover-panels ═══ */
{
  // 顶栏这四个入口：鼠标移上去就向下展开；移到面板里保持，离开后收起。
  // 点击仍然可用，但已经展开时点击不会再把面板关掉。
  const HOVER_KEY = 'pixiv-hover-panels';
  const hoverEnabled = () => {
    try { return localStorage.getItem(HOVER_KEY) !== '0'; } catch { return true; }
  };
  const pairs = [
    { btn: document.getElementById('filterTopBtn'), panel: document.querySelector('.filter-dd'), kind: 'dd' },
    { btn: document.getElementById('scanSettingsBtn'), panel: document.querySelector('.dd.scan-panel'), kind: 'dd' },
    { btn: document.getElementById('settingsBtn'), panel: document.getElementById('appSettings'), kind: 'dialog' },
    { btn: document.getElementById('appearanceBtn'), panel: document.getElementById('appearancePop'), kind: 'dd' },
  ].filter((p) => p.btn && p.panel);
  const isOpen = (p) => p.kind === 'dialog' ? p.panel.open : !p.panel.hidden;
  const closePanel = (p) => {
    p.pinned = false;
    if (p.kind === 'dialog') {
      if (p.panel.open) p.panel.close();
    } else {
      p.panel.hidden = true;
      if (p.btn.hasAttribute('aria-expanded')) p.btn.setAttribute('aria-expanded', 'false');
    }
  };
  const openPanel = (p) => {
    if (isOpen(p)) return;
    p.pinned = false;
    for (const other of pairs) if (other !== p) closePanel(other);
    p.btn.click();
  };
  for (const p of pairs) {
    let timer = 0;
    const cancel = () => clearTimeout(timer);
    const schedule = () => {
      if (!hoverEnabled()) return;
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (!hoverEnabled()) return;
        if (p.pinned) return;
        if (isOpen(p) && !p.btn.matches(':hover') && !p.panel.matches(':hover')) closePanel(p);
      }, 260);
    };
    p.btn.addEventListener('pointerenter', (e) => {
      if (e.pointerType !== 'mouse' || !hoverEnabled()) return;
      cancel();
      openPanel(p);
    });
    p.btn.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') schedule(); });
    p.panel.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') cancel(); });
    p.panel.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') schedule(); });
    // 在面板里点过东西就保持住，避免点「展开」后按钮移位让面板被鼠标离开误关。
    p.panel.addEventListener('pointerdown', () => { p.pinned = true; });
    p.panel.addEventListener('focusin', () => { p.pinned = true; });
  }
  // 已经悬停展开后，再点按钮不要触发原来的“再点一次收起”。
  document.addEventListener('click', (e) => {
    const btn = e.target.closest?.('#filterTopBtn, #scanSettingsBtn, #settingsBtn, #appearanceBtn');
    const p = btn && pairs.find((x) => x.btn === btn);
    if (hoverEnabled() && p && isOpen(p)) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);
  const hoverToggle = document.getElementById('hoverPanelsToggle');
  if (hoverToggle) {
    hoverToggle.checked = hoverEnabled();
    hoverToggle.addEventListener('change', () => {
      try { localStorage.setItem(HOVER_KEY, hoverToggle.checked ? '1' : '0'); } catch { /* 隐私模式忽略 */ }
    });
  }
}
