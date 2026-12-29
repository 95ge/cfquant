/* Display-only privacy. Raw account data, form values and API requests stay intact. */
(() => {
  const storageKey = 'cfquant.privacy.v1';
  const root = document.documentElement;
  let enabled = false, scheduled = false;
  try { enabled = localStorage.getItem(storageKey) === 'true'; } catch (_) {}
  const texts = new WeakMap(), attributes = new WeakMap(), inputTypes = new WeakMap();
  const identities = new Map();
  const skip = 'script,style,noscript,textarea,input,[data-privacy-ignore]';
  const inputSelector = 'input[name="account_id"],input[name$="_position_account_id"],input[name="display_name"],input[id$="AccountId"],input[id$="LoginAccount"],#accountDisplayNameInput';
  const optionSelector = '#accountInput option[value],#bindingAccountSelect option[value],#algoAccount option[value],select[data-test-binding] option[value],select[name="account_id"] option[value],select[name$="_position_account_id"] option[value],#monitorFilters select[name="account"] option[value]';
  const tables = [
    ['#positionsBody,#tradePositionsBody', ['code', 'name', 'number', 'number', 'number', 'number', 'number']],
    ['#pairPositionsBody', ['code', 'name', 'number', 'number', 'number']],
    ['#ordersBody,#tradeOrdersBody', [null, null, null, null, 'code', 'name', 'number', 'number', null, null, 'account']],
    ['#tradeTradesBody', [null, 'code', 'name', 'number', 'number', 'number']],
    ['#monitorEvents', [null, null, 'account', null, 'code', null, 'block']],
  ];
  const attributeNames = ['title', 'aria-label', 'aria-valuetext', 'data-help-text'];

  function mask(value, kind = 'number') {
    const text = String(value ?? '').trim();
    if (!text || ['--', '—', '-'].includes(text)) return String(value ?? '');
    if (kind === 'account') return '****';
    if (kind === 'name') return Array.from(text)[0] + '***';
    if (kind === 'code') {
      const suffix = text.match(/\.[A-Z]+$/i)?.[0] || '';
      return Array.from(text.slice(0, text.length - suffix.length)).slice(0, 2).join('') + '****' + suffix;
    }
    return '***';
  }

  function remember(value, kind = 'account') {
    const text = String(value ?? '').trim();
    if (text.length >= 4 && !['****', '***', 'default'].includes(text)) identities.set(text, mask(text, kind));
  }

  function collectAccounts() {
    // The console's state is read only. It may not exist during HTML parsing.
    try {
      if (typeof state !== 'undefined') {
        remember(state.accountId);
        for (const config of Object.values(state.accountConfigs || {})) {
          for (const key of ['account_id', 'display_name', 'account_name']) remember(config[key]);
          remember(config.qmt_auto_login?.login_account);
        }
      }
    } catch (_) {}
    document.querySelectorAll('[data-account-id]').forEach(node => remember(node.dataset.accountId));
    document.querySelectorAll(inputSelector).forEach(node => remember(node.value));
  }

  function mark(selector, kind) {
    document.querySelectorAll(selector).forEach(node => {
      if (node.dataset.privacyKind !== kind) node.dataset.privacyKind = kind;
    });
  }

  function annotate() {
    mark('.binding-account-cell strong,.binding-name-cell strong,.log-account,#monitorAccounts strong,#accountPairList .pair-row > span,#bindingAccountConfigList .config-info > strong', 'account');
    mark('#assetGrid strong,#pairAssetGrid strong,#positionCount,#orderCount', 'number');
    // Diagnostic JSON can include complete accounts, positions and trade amounts.
    mark('pre.json-box,.log-detail pre', 'block');
    document.querySelectorAll(optionSelector).forEach(node => {
      if (node.value) node.dataset.privacyKind = 'account';
    });
    for (const [selector, kinds] of tables) {
      document.querySelectorAll(selector).forEach(body => {
        for (const row of body.rows) {
          if (row.cells.length !== kinds.length) continue; // Keep empty-state messages.
          kinds.forEach((kind, i) => { if (kind) row.cells[i].dataset.privacyKind = kind; });
        }
      });
    }
    document.querySelectorAll('#monitorEvents tr').forEach(row => {
      if (row.cells.length === 7 && row.cells[3].textContent.trim() === '成交') row.cells[5].dataset.privacyKind = 'number';
    });
    // Financial values in algorithm-task details, including new child orders.
    mark('#algoDetail dd,#algoDetail .algo-id,#algoConfirm dd', 'number');
    document.querySelectorAll('#algoDetail th').forEach((header, index) => {
      if (!/委托编号|委托价|委托量|成交量/.test(header.textContent)) return;
      header.closest('table').querySelectorAll('tbody tr').forEach(row => {
        if (row.cells[index]) row.cells[index].dataset.privacyKind = 'number';
      });
    });
  }

  function replacementPattern() {
    const keys = [...identities.keys()].sort((a, b) => b.length - a.length);
    return keys.length ? new RegExp(keys.map(key => key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|'), 'g') : null;
  }

  function redact(value, pattern) {
    return pattern ? String(value).replace(pattern, text => identities.get(text)) : String(value);
  }

  function originalText(node) {
    const previous = texts.get(node);
    return previous && node.data === previous.masked ? previous.original : node.data;
  }

  function refresh() {
    scheduled = false;
    observer.disconnect();
    try {
      annotate();
      collectAccounts();
      // Collect displayed securities before masking them, also for tooltips/errors.
      document.querySelectorAll('[data-privacy-kind="code"],[data-privacy-kind="name"]').forEach(node => {
        if (node.childNodes.length === 1 && node.firstChild.nodeType === Node.TEXT_NODE) {
          remember(originalText(node.firstChild), node.dataset.privacyKind);
        }
      });
      const pattern = enabled ? replacementPattern() : null;
      const walker = document.createTreeWalker(document.body || root, NodeFilter.SHOW_TEXT);
      let node;
      while ((node = walker.nextNode())) {
        if (node.parentElement?.closest(skip)) continue;
        const option = node.parentElement?.closest('option');
        if (option && !option.hasAttribute('value')) continue; // Its text is also its business value.
        const original = originalText(node);
        const owner = node.parentElement?.closest('[data-privacy-kind]');
        const masked = enabled && original.trim()
          ? (owner ? mask(original, owner.dataset.privacyKind) : redact(original, pattern)) : original;
        if (masked !== original) texts.set(node, { original, masked });
        else texts.delete(node);
        if (node.data !== masked) node.data = masked;
      }
      document.querySelectorAll(attributeNames.map(name => '[' + name + ']').join(',')).forEach(element => {
        if (element.closest('[data-privacy-ignore]')) return;
        const saved = attributes.get(element) || new Map();
        for (const name of attributeNames) {
          const current = element.getAttribute(name);
          if (current == null) { saved.delete(name); continue; }
          const prior = saved.get(name);
          const original = prior && current === prior.masked ? prior.original : current;
          const owner = element.closest('[data-privacy-kind]');
          const masked = !enabled ? original : (owner && !element.matches('input,select,textarea')
            ? mask(original, owner.dataset.privacyKind) : redact(original, pattern));
          if (original !== masked) saved.set(name, { original, masked });
          else saved.delete(name);
          if (current !== masked) element.setAttribute(name, masked);
        }
        attributes.set(element, saved);
      });
      document.querySelectorAll(inputSelector).forEach(input => {
        if (enabled && ['text', 'tel', 'email', 'search', 'url'].includes(input.type)) {
          inputTypes.set(input, input.type);
          input.type = 'password';
          input.dataset.privacyInput = 'true';
        } else if (!enabled && inputTypes.has(input)) {
          input.type = inputTypes.get(input);
          inputTypes.delete(input);
          delete input.dataset.privacyInput;
        }
      });
    } finally {
      if (enabled) observer.observe(root, { subtree: true, childList: true, characterData: true,
        attributes: true, attributeFilter: [...attributeNames, 'value', 'data-privacy-kind', 'type'] });
    }
  }

  function schedule() {
    if (scheduled) return;
    scheduled = true;
    queueMicrotask(refresh);
  }

  function syncSwitch() {
    root.dataset.privacy = enabled ? 'on' : 'off';
    const button = document.getElementById('privacyToggleBtn');
    if (!button) return;
    button.setAttribute('aria-checked', String(enabled));
    button.title = enabled ? '隐私保护已开启，点击显示账号和持仓详情' : '开启后隐藏账号、资金和持仓详情';
    document.getElementById('privacyToggleState').textContent = enabled ? '已开启' : '已关闭';
  }

  function setEnabled(value, persist = true) {
    enabled = !!value;
    if (persist) { try { localStorage.setItem(storageKey, String(enabled)); } catch (_) {} }
    syncSwitch();
    refresh();
  }

  const observer = new MutationObserver(schedule);
  window.CfquantPrivacy = {
    isEnabled: () => enabled,
    setEnabled,
    refresh: schedule,
    // Use for browser-native dialogs, whose text is outside the page DOM.
    message(value) { collectAccounts(); return enabled ? redact(value, replacementPattern()) : String(value); },
  };
  syncSwitch();
  refresh();
  document.addEventListener('input', () => { if (enabled) schedule(); });
  window.addEventListener('storage', event => {
    if (event.key === storageKey || event.key === null) setEnabled(event.newValue === 'true', false);
  });
  function ready() {
    document.getElementById('privacyToggleBtn')?.addEventListener('click', () => setEnabled(!enabled));
    syncSwitch();
    refresh();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready, { once: true });
  else ready();
})();
