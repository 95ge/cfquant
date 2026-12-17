/* Python reference stays offline until an explicit online-test submission. */
(() => {
  'use strict';
  const data = window.CFQUANT_PYTHON_API;
  if (!data) return;
  const extensions = [...(window.CFQUANT_CFTRADER_API || []), ...(window.CFQUANT_NOTIFY_API || [])];
  const nativeEntries = window.CFQUANT_QMT_INNER_API?.entries || [];
  const entries = [...nativeEntries, ...extensions, ...data.entries, ...data.references];
  const byId = new Map(entries.map(entry => [entry.id, entry]));
  const modules = { notify: '消息推送', qmt_inner: '大 QMT 内置 · QmtInnerApi', cftrader: 'cftrader', xtdata: 'XtData 行情', trader: 'XtQuantTrader 交易', callback: 'XtQuantTraderCallback', type: '交易数据结构', reference: '概述与附录' };
  const labels = { native: '原生调用 · 依终端能力', extension: 'cfquant 独立接口', supported: '已适配', partial: '部分适配', unverified: '尚未支持 · 条件待验证', unsupported: '尚未支持', reference: '参考资料' };
  const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
  const inline = value => esc(value).replace(/`([^`]+)`/g, '<code>$1</code>');
  let root, nav, doc, legacy, article, current = 'guide', query = '', filter = '', codeIndex = 0;
  // Keep the API directory compact when the documentation view is opened.
  // Users can still expand every group with the toggle beside the search box.
  let groupsExpanded = false;
  const codeValues = new Map();
  const codeBlock = (value, title) => {
    const id = String(++codeIndex);
    codeValues.set(id, value);
    return `<div class="python-code"><div class="python-code-head"><span>${esc(title)}</span><button type="button" data-python-copy="${id}" aria-label="复制${esc(title)}">复制</button></div><pre class="guide-code" data-language="python" tabindex="0"><code>${esc(value)}</code></pre></div>`;
  };
  const badge = entry => `<span class="python-status ${entry.status}">${labels[entry.status]}</span>`;

  function sourceBlock(entry) {
    return `<details class="python-original"><summary>讯投在线原文</summary><p><a href="${esc(entry.source)}" target="_blank" rel="noopener noreferrer">在讯投文档中打开本节</a></p><div data-python-original="${esc(entry.source)}" data-original-name="${esc(entry.name)}"></div></details>`;
  }

  function table(headers, rows) {
    return `<div class="guide-table-wrap"><table><thead><tr>${headers.map(h => `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(row => `<tr>${row.map(cell => `<td>${inline(cell)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }

  function renderDocument(entry) {
    codeValues.clear();
    codeIndex = 0;
    const api = entry.module !== 'reference';
    const extension = entry.status === 'extension';
    const native = entry.module === 'qmt_inner';
    const supported = ['supported', 'partial', 'extension', 'native'].includes(entry.status);
    let reference = `<p>${inline(entry.description)}</p>`;
    if (entry.signature) reference += codeBlock(entry.signature, native ? 'QmtInnerApi 调用签名' : extension ? 'cftrader 接口签名' : '原版接口签名');
    if (entry.nativeSignature) reference += codeBlock(entry.nativeSignature, 'QMT 原生原型');
    const nativeSession = native ? window.CFQUANT_QMT_INNER_API : null;
    if (nativeSession?.sessionHelp) {
      reference += `<div data-qmt-session-params><h4>账号路由参数 · QmtInnerApi</h4><p>${inline(nativeSession.sessionHelp)}</p>`;
      if (entry.name !== 'QmtInnerApi') reference += table(['参数', '默认值', '含义'], nativeSession.sessionParameters.map(p => ['`' + p.name + '`', '`' + p.default + '`', p.help]));
      reference += '</div>';
    }
    if (entry.parameters?.length) reference += `<h4>${extension || native ? '调用参数' : '原版参数'}</h4>` + table(['参数', '默认值', '含义'], entry.parameters.map(p => ['`' + p.name + '`', '`' + p.default + '`', p.help]));
    if (entry.orderFields?.length) reference += '<h4>orders 逐笔字段</h4>' + table(['字段', '默认值', '含义'], entry.orderFields.map(p => ['`' + p.name + '`', '`' + p.default + '`', p.help]));
    if (entry.fields?.length) reference += '<h4>原版字段 / 类型</h4>' + table(['字段', '类型 / 含义'], entry.fields.map(row => ['`' + row[0] + '`', row[1]]));
    if (entry.originalReturns) reference += `<h4>原版返回</h4><p>${inline(entry.originalReturns)}</p>`;
    if (api && !entry.signature && entry.module !== 'type') reference += '<p class="python-muted">官方在版本说明或示例中提及此名称，未提供独立的完整签名。下方 cfquant 签名来自当前 SDK。</p>';
    if (entry.originalExample) reference += `<details class="python-old-example"><summary>原来：xtquant 调用示例</summary>${codeBlock(entry.originalExample, 'xtquant 示例')}</details>`;
    if (!extension) reference += sourceBlock(entry);
    let solution = `<div class="python-section-title"><h3>${extension ? '调用示例与结果' : 'cfquant 解决方案'}</h3>${badge(entry)}</div>`;
    if (entry.note) solution += `<p class="python-compat-note ${entry.status}">${inline(entry.note)}</p>`;
    if (entry.sdkSignature) solution += codeBlock(entry.sdkSignature, '当前 cfquant 签名');
    if (entry.resultHelp) solution += `<h4>返回值与处理</h4><p>${inline(entry.resultHelp)}</p>`;
    if (entry.resultRows?.length) solution += table(['字段 / 状态', '含义'], entry.resultRows);
    solution += `<p>${inline(entry.usage)}</p>`;
    if (entry.example) solution += codeBlock(entry.example, entry.exampleTitle || '现在：cfquant 示例');
    if (extension && entry.module === 'cftrader') solution += `<button type="button" data-python-cftrader-guide="${entry.operation === 'algorithm' ? 'algorithm' : 'cftrader'}">${entry.operation === 'algorithm' ? '算法交易完整教程' : 'cftrader 完整教程'}</button>`;
    if (api && !supported) solution += '<p class="python-unavailable">尚未支持</p>';
    if (entry.related?.length) solution += `<div class="python-related">${entry.related.map(id => `<button type="button" data-python-entry="${esc(id)}">${esc(byId.get(id)?.name || id)}</button>`).join('')}</div>`;
    const index = entries.indexOf(entry);
    doc.innerHTML = `<header class="python-document-head"><div class="python-breadcrumb">${esc(modules[entry.module])} / ${esc(entry.group)}</div><h2 tabindex="-1">${esc(entry.name)}</h2>${entry.title ? `<p>${esc(entry.title)}</p>` : ''}<div class="python-document-meta">${badge(entry)}${extension ? '' : `<a href="${esc(entry.source)}" target="_blank" rel="noopener noreferrer">讯投来源</a>`}<button type="button" data-python-link>复制链接</button></div></header><section class="python-reference-section"><h3>${extension ? (entry.module === 'notify' ? '消息推送接口' : 'cftrader 独立接口') : '讯投 API 参考'}</h3>${reference}</section><section class="python-reference-section python-solution">${solution}</section><footer class="python-document-footer">${index > 0 ? `<button type="button" data-python-entry="${esc(entries[index - 1].id)}">上一节：${esc(entries[index - 1].name)}</button>` : '<span></span>'}${index < entries.length - 1 ? `<button type="button" data-python-entry="${esc(entries[index + 1].id)}">下一节：${esc(entries[index + 1].name)}</button>` : ''}</footer>`;
    doc.querySelector('.python-document-meta').insertAdjacentHTML('beforeend', window.CfquantApiTester?.button(entry) || '');
    const testHost = document.createElement('section');
    testHost.className = 'api-inline-test';
    testHost.hidden = true;
    doc.querySelector('header').after(testHost);
    doc.querySelector('[data-python-test]')?.addEventListener('click', event => {
      const open = testHost.hidden;
      if (open) window.CfquantApiTester.mount(testHost, entry);
      testHost.hidden = !open;
      event.currentTarget.setAttribute('aria-expanded', String(open));
      if (open) testHost.querySelector('h3')?.focus({ preventScroll: true });
    });
    doc.querySelectorAll('.python-original').forEach(details => details.addEventListener('toggle', () => {
      const holder = details.querySelector('[data-python-original]');
      if (!details.open || holder.firstChild) return;
      const frame = document.createElement('iframe');
      frame.src = holder.dataset.pythonOriginal;
      frame.title = '讯投原文：' + holder.dataset.originalName;
      frame.referrerPolicy = 'no-referrer';
      frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-popups');
      holder.append(frame);
    }));
  }

  function matches(entry) {
    const statusMatch = !filter || (filter === 'unavailable' ? ['unverified', 'unsupported'].includes(entry.status) : entry.status === filter);
    const words = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
    const haystack = [entry.name, entry.title, entry.description, entry.note, entry.group, modules[entry.module]].join(' ').toLowerCase();
    return statusMatch && words.every(word => haystack.includes(word));
  }

  function renderNav() {
    const visible = entries.filter(matches);
    const groups = new Map();
    const nativeGroups = new Map();
    for (const entry of visible) {
      if (entry.module === 'qmt_inner') {
        if (!nativeGroups.has(entry.group)) nativeGroups.set(entry.group, []);
        nativeGroups.get(entry.group).push(entry);
        continue;
      }
      const key = modules[entry.module] + ' / ' + entry.group;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(entry);
    }
    const groupHtml = ([name, list]) => `<details class="python-nav-group"${groupsExpanded ? ' open' : ''}><summary>${esc(name)} <span>${list.length}</span></summary>${list.map(entry => `<button type="button" class="python-nav-entry ${current === entry.id ? 'active' : ''}" data-python-entry="${esc(entry.id)}" ${current === entry.id ? 'aria-current="page"' : ''}><strong><i class="python-status-dot ${entry.status}" aria-label="${labels[entry.status]}"></i>${esc(entry.name)}</strong><span>${esc(entry.title || entry.description)}</span></button>`).join('')}</details>`;
    const nativeHtml = nativeGroups.size ? `<details class="python-nav-group python-native-group" data-python-native-group${groupsExpanded ? ' open' : ''}><summary>大 QMT 内置接口 <span>${visible.filter(entry => entry.module === 'qmt_inner').length}</span></summary>${[...nativeGroups].map(groupHtml).join('')}</details>` : '';
    nav.innerHTML = `<button type="button" class="python-nav-entry ${current === 'guide' ? 'active' : ''}" data-python-entry="guide" ${current === 'guide' ? 'aria-current="page"' : ''}><strong>接入与迁移</strong><span>安装、查询、交易及多账号示例</span></button><p class="python-nav-count" role="status">${visible.length} 个条目</p>` + (visible.length ? nativeHtml + [...groups].map(groupHtml).join('') : '<p class="python-empty">没有匹配的接口</p><button type="button" data-python-reset>清除筛选</button>');
    syncGroupToggle();
  }

  function syncGroupToggle() {
    const button = root?.querySelector('[data-python-groups-toggle]');
    if (!button || !nav) return;
    const groups = [...nav.querySelectorAll('.python-nav-group')];
    const allExpanded = groups.length > 0 && groups.every(group => group.open);
    button.disabled = groups.length === 0;
    button.textContent = allExpanded ? '全部收起' : '全部展开';
    button.setAttribute('aria-label', allExpanded ? '收起全部 API 分组' : '展开全部 API 分组');
  }

  function toggleAllGroups() {
    const groups = [...nav.querySelectorAll('.python-nav-group')];
    if (!groups.length) return;
    const shouldExpand = groups.some(group => !group.open);
    groups.forEach(group => { group.open = shouldExpand; });
    groupsExpanded = shouldExpand;
    syncGroupToggle();
  }

  function select(id, { focus = true, history = true } = {}) {
    if (id !== 'guide' && !byId.has(id)) id = 'guide';
    current = id;
    legacy.hidden = id !== 'guide';
    doc.hidden = id === 'guide';
    if (id !== 'guide') renderDocument(byId.get(id));
    renderNav();
    root.classList.remove('python-nav-open');
    root.querySelector('[data-python-menu]').setAttribute('aria-expanded', 'false');
    const scroller = root.querySelector('.python-reading-pane');
    scroller.scrollTop = 0;
    if (focus) {
      const heading = (id === 'guide' ? legacy : doc).querySelector('h2, h3');
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
    }
    if (history) {
      const url = new URL(location.href);
      url.hash = 'python-api=' + encodeURIComponent(id);
      window.history.pushState(null, '', url);
    }
  }

  async function copy(text, button) {
    const label = button.textContent;
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(text);
      else throw new Error('Clipboard fallback');
    } catch {
      const input = document.createElement('textarea');
      input.value = text;
      input.className = 'python-clipboard-fallback';
      root.append(input);
      input.select();
      const ok = document.execCommand('copy');
      input.remove();
      button.focus({ preventScroll: true });
      if (!ok) {
        button.textContent = '复制失败';
        setTimeout(() => { button.textContent = label; }, 1800);
        return;
      }
    }
    button.textContent = '已复制';
    setTimeout(() => { button.textContent = label; }, 1800);
  }

  function idFromHash() {
    if (!location.hash.startsWith('#python-api=')) return null;
    try { return decodeURIComponent(location.hash.slice(12)); } catch { return 'guide'; }
  }

  function mount() {
    if (root) return;
    article = document.querySelector('[data-guide-panel="python"]');
    if (!article) return;
    legacy = document.createElement('div');
    legacy.className = 'python-legacy';
    while (article.firstChild) legacy.append(article.firstChild);
    const counts = data.entries.reduce((result, entry) => { result[entry.status] = (result[entry.status] || 0) + 1; return result; }, {});
    root = document.createElement('div');
    root.className = 'python-reference';
    root.innerHTML = `<header class="python-reference-head"><button type="button" data-python-back>返回教程</button><h2>Python 接入</h2><span class="python-reference-version">适配清单 ${esc(data.updated)}</span><button type="button" data-python-menu aria-expanded="false" aria-controls="pythonReferenceSidebar">API 目录</button></header><div class="python-reference-body"><aside id="pythonReferenceSidebar" class="python-reference-sidebar"><div class="python-search"><div class="python-search-head"><label for="pythonApiSearch">API 文档</label><button type="button" class="python-groups-toggle" data-python-groups-toggle aria-controls="pythonApiNav">全部收起</button></div><input id="pythonApiSearch" type="search" placeholder="搜索接口或中文功能" autocomplete="off"><label class="python-filter-label" for="pythonApiFilter">适配状态</label><select id="pythonApiFilter"><option value="">全部状态</option><option value="supported">已适配 (${counts.supported || 0})</option><option value="partial">部分适配 (${counts.partial || 0})</option><option value="unavailable">尚未支持 (${(counts.unverified || 0) + (counts.unsupported || 0)})</option><option value="reference">概述与附录</option></select></div><nav id="pythonApiNav" class="python-api-nav" aria-label="Python API 目录"></nav></aside><div class="python-reading-pane"><div class="python-reference-scope">${data.entries.length} 个接口、回调与数据结构。${counts.supported || 0} 已适配，${counts.partial || 0} 部分适配，${(counts.unverified || 0) + (counts.unsupported || 0)} 尚未支持。当前清单覆盖高级 / 通用模式共用桥，独立内嵌旧桥另行核对。</div><div class="python-api-document"></div></div></div>`;
    article.append(root);
    const extensionFilter = document.createElement('option');
    extensionFilter.value = 'extension';
    extensionFilter.textContent = `cfquant 独立接口 (${extensions.length})`;
    root.querySelector('#pythonApiFilter').append(extensionFilter);
    const nativeFilter = document.createElement('option');
    nativeFilter.value = 'native';
    nativeFilter.textContent = `大 QMT 内置接口 (${nativeEntries.length})`;
    root.querySelector('#pythonApiFilter').append(nativeFilter);
    root.querySelector('.python-reference-scope').append(` 大 QMT 内置接口提供 ${window.CFQUANT_QMT_INNER_API?.methodCount || 0} 个原生方法、${window.CFQUANT_QMT_INNER_API?.callbackCount || 0} 个回调注册及 3 个会话管理条目，终端支持范围通过 capabilities() 查询。`);
    root.querySelector('.python-reference-scope').append(` cftrader 另提供 ${extensions.length} 个独立接口，包含批量交易、TWAP / VWAP / POV、条件单、仓位计算与下单计划。`);
    nav = root.querySelector('.python-api-nav');
    doc = root.querySelector('.python-api-document');
    doc.before(legacy);
    root.querySelector('#pythonApiSearch').addEventListener('input', event => { query = event.target.value; renderNav(); });
    root.querySelector('#pythonApiFilter').addEventListener('change', event => { filter = event.target.value; renderNav(); });
    root.addEventListener('click', event => {
      const summary = event.target.closest('summary');
      if (summary && summary.closest('.python-nav-group')) {
        window.setTimeout(syncGroupToggle, 0);
        return;
      }
      const button = event.target.closest('button');
      if (!button) return;
      if (button.hasAttribute('data-python-entry')) select(button.dataset.pythonEntry);
      else if (button.hasAttribute('data-python-copy')) copy(codeValues.get(button.dataset.pythonCopy), button);
      else if (button.hasAttribute('data-python-link')) copy(location.href, button);
      else if (button.hasAttribute('data-python-cftrader-guide')) {
        const topic = button.dataset.pythonCftraderGuide || 'cftrader';
        setTutorialTopic(topic);
        const heading = document.querySelector(`[data-guide-panel="${topic}"] h3`);
        heading.setAttribute('tabindex', '-1');
        heading.scrollIntoView({ block: 'start' });
        heading.focus({ preventScroll: true });
      }
      else if (button.hasAttribute('data-python-back')) {
        setTutorialTopic('deploy');
        document.querySelector('.tutorial-menu-item[data-guide="python"]')?.focus({ preventScroll: true });
      } else if (button.hasAttribute('data-python-menu')) {
        const open = root.classList.toggle('python-nav-open');
        button.setAttribute('aria-expanded', String(open));
        if (open) root.querySelector('#pythonApiSearch').focus();
      } else if (button.hasAttribute('data-python-groups-toggle')) {
        toggleAllGroups();
      } else if (button.hasAttribute('data-python-reset')) {
        query = filter = '';
        root.querySelector('#pythonApiSearch').value = '';
        root.querySelector('#pythonApiFilter').value = '';
        renderNav();
      }
    });
    select(idFromHash() || 'guide', { focus: false, history: false });
  }

  window.addEventListener('hashchange', () => {
    const id = idFromHash();
    if (id === null) return;
    setTutorialTopic('python');
    mount();
    select(id, { history: false });
  });
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#python-api="]');
    if (!link) return;
    event.preventDefault();
    let id;
    try { id = decodeURIComponent(link.hash.slice(12)); } catch { return; }
    window.CfquantPythonReference.open(id);
  });
  window.CfquantPythonReference = { mount, idFromHash, open(id) {
    setTutorialTopic('python');
    mount();
    query = filter = '';
    root.querySelector('#pythonApiSearch').value = '';
    root.querySelector('#pythonApiFilter').value = '';
    select(id);
  } };
})();
