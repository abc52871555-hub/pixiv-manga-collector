/* 按钮水波纹与忙碌状态。必须在 app.js 之前加载。 */
(() => {
  let clicked = null;
  document.addEventListener('pointerdown', (e) => {
    const b = e.target.closest?.('.btn, .icon-btn');
    if (!b || b.disabled) return;
    const r = b.getBoundingClientRect();
    const d = Math.hypot(r.width, r.height) * 2;
    const s = document.createElement('span');
    s.className = 'ripple';
    s.style.cssText = `width:${d}px;height:${d}px;left:${e.clientX - r.left - d / 2}px;top:${e.clientY - r.top - d / 2}px`;
    b.append(s);
    setTimeout(() => s.remove(), 550);
  });
  // 只把“点击当下发出的请求”算到这个按钮上，轮询请求不受影响
  document.addEventListener('click', (e) => {
    clicked = e.target.closest?.('.btn') || null;
    setTimeout(() => { clicked = null; }, 0);
  }, true);
  const rawFetch = window.fetch.bind(window);
  window.fetch = (...args) => {
    const b = clicked;
    // 开关类和停止按钮要能随时再点，不锁
    if (!b || b.hasAttribute("aria-pressed") || /stop|cancel/i.test(b.id)) return rawFetch(...args);
    b.setAttribute('aria-busy', 'true');
    return rawFetch(...args).finally(() => b.removeAttribute('aria-busy'));
  };
})();
