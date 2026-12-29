/* Account-scoped algorithm tasks. Execution is always owned by the center. */
(() => {
  const root = document.getElementById('algorithmTrading');
  if (!root) return;
  const byId = id => document.getElementById(id);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, ch =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[ch]));
  const num = value => value == null ? '—' : Number(value).toLocaleString('zh-CN', {maximumFractionDigits:4});
  const fmt = new Intl.DateTimeFormat('zh-CN', {timeZone:'Asia/Shanghai', month:'2-digit', day:'2-digit',
    hour:'2-digit', minute:'2-digit', second:'2-digit', hourCycle:'h23'});
  const stamp = value => value ? fmt.format(Number(value) * 1000) : '—';
  const names = {TWAP:'时间均分', VWAP:'成交量加权', POV:'成交量参与'};
  const prices = {opponent:'对手一档', passive:'本方一档', limit:'固定限价'};
  const states = {RUNNING:'执行中', WAITING_SESSION:'等待交易时段', WAITING_MARKET:'等待行情',
    PAUSED:'已暂停', CANCELLING:'取消中', COMPLETED:'已完成', CANCELLED:'已取消', EXPIRED:'已到期',
    FAILED:'失败', REJECTED:'已拒绝', SUBMITTING:'提交中', WORKING:'已报', UNKNOWN:'待核实',
    CANCEL_PENDING:'待撤', FILLED:'已成交'};
  const finished = row => ['COMPLETED','CANCELLED','FAILED','EXPIRED'].includes(row.status);
  const side = cfg => Number(cfg.order_type) === 23 ? '买入' : '卖出';
  const stat = (key, value) => '<div><dt>' + esc(key) + '</dt><dd>' + esc(value) + '</dd></div>';
  const apiCall = (method, body) => api('/api/trade/algo/' + method, {
    method:'POST', body:JSON.stringify(body), signal:AbortSignal.timeout(20000)
  });
  root.innerHTML = [
    '<div class="algo-top"><label>交易账号<select id="algoAccount" aria-label="算法交易账号"></select></label>',
    '<div class="algo-tools"><span id="algoUpdated" role="status"></span>',
    '<label><input type="checkbox" id="algoAuto" checked>定时刷新 · 5 秒</label>',
    '<button type="button" id="algoRefresh" title="刷新算法任务" aria-label="刷新算法任务"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 0 1 9-9 9 9 0 0 1 6.74 3.03L21 9M21 3v6h-6M21 12a9 9 0 0 1-9 9 9 9 0 0 1-6.74-3.03L3 15M3 21v-6h6"/></svg></button></div></div>',
    '<div id="algoMessage" role="alert" hidden></div>',
    '<div class="algo-workspace"><form id="algoForm"><h3>新建算法单</h3><fieldset id="algoFields">',
    '<div class="algo-segment" role="group" aria-label="执行算法">',
    ...Object.keys(names).map(key => '<label><input type="radio" name="algo" value="'+key+'" '+(key==='TWAP'?'checked':'')+'><span>'+key+'</span></label>'),
    '</div><div class="algo-pair"><label>证券代码<input name="symbol" maxlength="9" required autocomplete="off" placeholder="600000.SH" pattern="[0-9]{6}[.](SH|SZ|BJ|sh|sz|bj)"></label>',
    '<div><span>方向</span><div class="algo-segment algo-side"><label><input name="side" type="radio" value="23" checked><span>买入</span></label>',
    '<label><input name="side" type="radio" value="24"><span>卖出</span></label></div></div></div>',
    '<div class="algo-pair"><label>总量（股）<input name="volume" type="number" required min="1" step="1" placeholder="目标数量"></label>',
    '<label>单笔上限（股）<input name="child" type="number" required min="1" step="1" value="200"></label></div>',
    '<div class="algo-pair"><label>报价方式<select name="pricing"><option value="opponent">对手一档</option><option value="passive">本方一档</option><option value="limit">固定限价</option></select></label>',
    '<label><span id="algoPriceLabel">最高买价（元）</span><input name="price" type="number" min="0.001" step="0.001" placeholder="必填" required></label></div>',
    '<div class="algo-pair"><label>间隔（秒）<input name="interval" type="number" required min="1" step="1" value="30"></label>',
    '<label>有效时长（秒）<input name="duration" type="number" required min="1" step="1" value="1800"></label></div>',
    '<label id="algoFit" class="algo-check"><input name="fit" type="checkbox" checked>按总量和单笔上限计算时长</label>',
    '<label id="algoVwap" hidden>历史成交量回看（交易日）<input name="days" type="number" min="1" step="1" value="20" required></label>',
    '<label id="algoPov" hidden>目标参与率（%）<input name="rate" type="number" min="0.01" max="100" step="0.01" value="10" required></label>',
    '<details><summary>执行设置</summary><label>预约开始（北京时间，留空立即启动）<input name="algoStart" type="datetime-local"></label>',
    '<label>子单超时撤单（秒）<input name="timeout" type="number" min="1" value="60" required></label></details>',
    '<div class="algo-estimate" id="algoEstimate"></div><button class="primary" id="algoPreview">核对并提交</button></fieldset></form>',
    '<div class="algo-tasks"><div class="algo-heading"><h3>算法任务 <span id="algoCount"></span></h3>',
    '<select id="algoFilter" aria-label="任务状态筛选"><option value="all">全部状态</option><option value="live">未结束</option><option value="done">已结束</option></select></div>',
    '<div class="algo-scroll" id="algoList"></div><section id="algoDetail" aria-label="任务详情"></section></div></div>',
    '<dialog id="algoConfirm" aria-labelledby="algoConfirmTitle"><h3 id="algoConfirmTitle"></h3><dl></dl><p></p>',
    '<div class="algo-actions"><button type="button" id="algoBack">返回</button><button class="primary" id="algoCommit" type="button">确认提交</button></div></dialog>'
  ].join('');
  const form = byId('algoForm'), f = form.elements, account = byId('algoAccount'), modal = byId('algoConfirm');
  const visible = () => state.appStarted && document.body.dataset.view === 'algorithms' && !document.hidden;
  let tasks = [], selected = '', version = 0, reading = false, writing = false, pending = null;
  let lastAccount = '', uncertain = null, timer;
  const accounts = () => accountConfigEntries().filter(x => x.enabled && ['STOCK','CREDIT'].includes(x.accountType));
  const binding = () => accounts().find(x => x.accountKey === account.value);
  const identity = row => ({account_id:row.accountId, account_key:row.accountKey, account_type:row.accountType, bridge_id:row.bridgeId});
  const accountLabel = row => [row.displayName, row.accountId, accountTypeLabel(row.accountType), row.bridgeId].filter(Boolean).join(' · ');
  function message(text = '', error = false) {
    const node = byId('algoMessage');
    node.textContent = text;
    node.hidden = !text;
    node.classList.toggle('algo-danger', error);
  }
  function estimate() {
    const twap = f.algo.value === 'TWAP', buying = f.side.value === '23';
    byId('algoFit').hidden = !twap;
    byId('algoVwap').hidden = f.days.disabled = f.algo.value !== 'VWAP';
    byId('algoPov').hidden = f.rate.disabled = f.algo.value !== 'POV';
    const count = f.volume.valueAsNumber / f.child.valueAsNumber;
    const interval = f.interval.valueAsNumber;
    const automatic = twap && f.fit.checked;
    f.duration.readOnly = automatic;
    if (automatic) f.duration.value = Number.isFinite(count) && count > 0 && interval > 0 ? Math.ceil(count) * interval : '';
    const fixed = f.pricing.value === 'limit';
    byId('algoPriceLabel').textContent = (fixed ? '委托价' : buying ? '最高买价' : '最低卖价') + '（元）';
    const level = fixed ? '固定限价' : (buying === (f.pricing.value === 'opponent') ? '卖一价' : '买一价');
    const seconds = +f.duration.value;
    const plan = [names[f.algo.value], level];
    if (seconds > 0 && interval > 0) {
      plan.push(num(Math.ceil(seconds / interval)) + ' 个时间片', num(seconds / 60) + ' 分钟');
    }
    byId('algoEstimate').textContent = plan.join(' · ');
  }
  form.addEventListener('input', estimate);
  f.symbol.addEventListener('change', () => { f.symbol.value = f.symbol.value.toUpperCase().trim(); });
  function validateWindow(body) {
    const start = body.start_time ? Date.parse(body.start_time + '+08:00') : Date.now();
    if (body.start_time && start <= Date.now()) throw new Error('预约开始时间须晚于当前时间。');
    const day = Math.floor((start / 1000 + 28800) / 86400) * 86400 - 28800;
    const seconds = start / 1000 - day;
    const available = [[34200,41400],[46800,53820]].reduce((sum,[a,b]) => sum + Math.max(0, b - Math.max(a, seconds)), 0);
    if (body.duration_seconds > available) throw new Error('当日可用交易时间不足，午休不计时，截止 14:57。请缩短时长或预约其他交易日。');
  }
  function buildOrder(row) {
    const body = {account:identity(row), algo:f.algo.value, stock_code:f.symbol.value.toUpperCase(),
      order_type:+f.side.value, order_volume:+f.volume.value, max_child_volume:+f.child.value,
      price_mode:f.pricing.value, limit_price:+f.price.value, duration_seconds:+f.duration.value,
      interval_seconds:+f.interval.value, child_timeout_seconds:+f.timeout.value};
    if (f.algoStart.value) body.start_time = f.algoStart.value;
    if (body.algo === 'POV') body.participation_rate = +f.rate.value / 100;
    if (body.algo === 'VWAP') body.lookback_days = +f.days.value;
    if (body.max_child_volume > body.order_volume) throw new Error('单笔上限不能大于目标总量。');
    if (Math.ceil(body.duration_seconds / body.interval_seconds) * body.max_child_volume < body.order_volume)
      throw new Error('可用时间片不足以提交目标总量，请增加时长或单笔上限。');
    validateWindow(body);
    return body;
  }
  function confirmAction(method, body, title, details, note, button) {
    pending = {method, body};
    byId('algoConfirmTitle').textContent = title;
    modal.querySelector('dl').innerHTML = stat('交易账号', accountLabel(binding())) + details;
    modal.querySelector('p').textContent = note;
    byId('algoCommit').textContent = button;
    modal.showModal();
    byId('algoBack').focus();
  }
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (writing || !binding()) return;
    try {
      const body = buildOrder(binding());
      const signature = JSON.stringify(body);
      body.request_key = uncertain?.signature === signature ? uncertain.key : 'web_' +
        Array.from(crypto.getRandomValues(new Uint32Array(4)), x => x.toString(16).padStart(8,'0')).join('');
      const extra = body.algo === 'POV' ? stat('目标参与率', num(body.participation_rate*100)+'%') :
        body.algo === 'VWAP' ? stat('历史回看', body.lookback_days+' 个交易日') : '';
      confirmAction('submit', body, '核对算法委托',
        stat('算法与方向', body.algo + ' · ' + side(body) + ' ' + body.stock_code) +
        stat('总量 / 单笔上限', num(body.order_volume) + ' / ' + num(body.max_child_volume) + ' 股') +
        stat('报价方式', prices[body.price_mode]) + stat(byId('algoPriceLabel').textContent, body.limit_price) +
        stat('开始时间', body.start_time?.replace('T',' ') || '立即启动') +
        stat('时长 / 间隔', body.duration_seconds + ' 秒 / ' + body.interval_seconds + ' 秒') +
        stat('超时撤单', body.child_timeout_seconds + ' 秒') + extra,
        '确认后由后台执行，关闭页面不会停止任务。', '确认提交');
    } catch (error) { message(error.message, true); }
  });
  byId('algoBack').onclick = () => modal.close();
  modal.onclose = () => { pending = null; };
  const actionNames = {pause:'暂停', resume:'恢复', cancel:'取消任务'};
  const statusText = code => states[code] || code || '—';
  function renderTasks() {
    const filter = byId('algoFilter').value;
    const rows = tasks.filter(row => filter === 'all' || finished(row) === (filter === 'done'));
    const active = rows.find(row => row.algo_id === selected) || rows[0];
    selected = active?.algo_id || '';
    byId('algoCount').textContent = rows.length;
    const list = byId('algoList');
    if (!active) {
      list.lastMarkup = null;
      list.innerHTML = '<p class="algo-empty">' + (!binding() ? '暂无可用的股票或信用账号' : '暂无符合条件的算法任务') + '</p>';
      byId('algoDetail').replaceChildren();
      return;
    }
    const markup = '<table><thead><tr><th>证券 / 算法</th><th>状态</th><th>成交 / 总量（股）</th><th>创建时间</th></tr></thead><tbody>' +
      rows.map(row => {
        const cfg = row.config;
        const percent = Math.min(100, Math.max(0, row.filled_volume / cfg.order_volume * 100)) || 0;
        return '<tr data-id="'+esc(row.algo_id)+'" class="'+(row === active?'is-selected':'')+'">' +
          '<td><button type="button" data-privacy-kind="code" aria-pressed="'+(row === active)+'">'+esc(cfg.stock_code)+'</button>' +
          '<small>'+esc(cfg.algo)+' · '+side(cfg)+'</small></td><td data-status="'+esc(row.status)+'">'+esc(statusText(row.status))+'</td>' +
          '<td data-privacy-kind="number">'+num(row.filled_volume)+' / '+num(cfg.order_volume)+'<progress max="100" value="'+percent+'" aria-label="成交进度"></progress></td>' +
          '<td>'+stamp(row.created_at)+'</td></tr>';
      }).join('') + '</tbody></table>';
    if (list.lastMarkup !== markup) {
      const focusId = list.contains(document.activeElement) && document.activeElement.closest('tr')?.dataset.id;
      list.innerHTML = markup;
      list.lastMarkup = markup;
      if (focusId) list.querySelector('tr[data-id="'+CSS.escape(focusId)+'"] button')?.focus({preventScroll:true});
    }
    detail(active);
  }
  function detail(row) {
    const cfg = row.config;
    const node = byId('algoDetail');
    const actions = finished(row) || row.stop_reason || row.status === 'CANCELLING' ? [] :
      [row.status === 'PAUSED' ? 'resume' : 'pause','cancel'];
    const note = row.last_error || ({
      WAITING_MARKET:'正在等待有效行情，请核对共享行情源、行情时间和盘口报价。',
      PAUSED:'已暂停新增委托，已报子单的撤单结果以回报为准。',
      CANCELLING:'正在核对未完成子单的撤单结果。'
    })[row.status];
    const children = (row.children || []).slice().reverse();
    const markup = '<div class="algo-heading"><h3><span data-privacy-kind="code">'+esc(cfg.stock_code)+'</span> · '+esc(cfg.algo)+' '+side(cfg)+'</h3>' +
      '<div class="algo-actions">'+actions.map(action => '<button type="button" data-op="'+action+'">'+actionNames[action]+'</button>').join('')+'</div></div>' +
      '<div class="algo-id">'+esc(row.algo_id)+'</div>' +
      (note ? '<div class="algo-notice">'+esc(note)+'</div>' : '') +
      '<dl>'+stat('已成交（股）', num(row.filled_volume)) + stat('在途（股）',num(row.reserved_volume)) +
      stat('剩余（股）',num(row.remaining_volume)) + stat('成交均价',num(row.average_price)) +
      stat('报价 / 限价', (prices[cfg.price_mode] || cfg.price_mode) + ' / ' + num(cfg.limit_price)) +
      stat('单笔上限',num(cfg.max_child_volume)+' 股') + stat('间隔',num(cfg.interval_seconds)+' 秒') +
      stat('截止时间',stamp(cfg.windows?.at(-1)?.[1])) +
      (cfg.algo === 'POV' ? stat('目标参与率', num(cfg.participation_rate * 100)+'%') : '') +
      (cfg.algo === 'VWAP' ? stat('历史回看', num(cfg.lookback_days || 20)+' 个交易日') : '') +
      '</dl><h4>子单明细 · '+children.length+'</h4>' +
      (children.length ? '<div class="algo-scroll"><table><thead><tr><th>发出时间</th><th>委托编号</th><th>委托价</th><th>委托量</th><th>成交量</th><th>状态</th></tr></thead><tbody>'+
        children.map(child => '<tr><td>'+stamp(child.created_at)+'</td><td>'+esc(child.order_id || '—')+'</td><td>'+num(child.price)+'</td><td>'+
          num(child.volume)+'</td><td>'+num(child.filled)+'</td><td>'+esc(statusText(child.state))+'</td></tr>').join('')+
        '</tbody></table></div>' : '<p class="algo-empty">暂无子单</p>');
    if (node.lastMarkup !== markup || !node.childElementCount) {
      const old = node.querySelector('.algo-scroll');
      const top = old?.scrollTop, left = old?.scrollLeft;
      node.innerHTML = markup;
      node.lastMarkup = markup;
      const table = node.querySelector('.algo-scroll');
      if (old && table) { table.scrollTop = top; table.scrollLeft = left; }
    }
  }
  byId('algoList').onclick = event => {
    const tr = event.target.closest('tr[data-id]');
    if (tr) { selected = tr.dataset.id; renderTasks(); }
  };
  byId('algoDetail').onclick = event => {
    const method = event.target.closest('[data-op]')?.dataset.op;
    const row = tasks.find(item => item.algo_id === selected);
    if (!row || !method || writing || !binding()) return;
    const text = {pause:'暂停新增委托，并请求撤销未完成的子单。', resume:'恢复后可继续发出子单，原截止时间保持不变。',
      cancel:'请求撤销活动子单并终止任务。已成交部分保留，取消后不可恢复。'};
    confirmAction(method, {account:identity(binding()),algo_id:selected}, actionNames[method],
      stat('委托',row.config.stock_code + ' · ' + row.config.algo + ' ' + side(row.config)) +
      stat('任务编号',selected) + stat('已成交',num(row.filled_volume)+' 股'), text[method], '确认'+actionNames[method]);
  };
  function lock() {
    account.disabled = writing || !account.options.length;
    byId('algoFields').disabled = writing || !binding();
    byId('algoRefresh').disabled = writing || reading || !binding();
    root.querySelectorAll('[data-op]').forEach(btn => { btn.disabled = writing; });
  }
  async function refresh() {
    const row = binding();
    if (!visible() || reading || writing || modal.open || !row) return;
    const rev = version;
    reading = true;
    lock();
    try {
      const result = await apiCall('list', {account:identity(row)});
      if (rev !== version) return;
      if (!Array.isArray(result)) throw new Error('返回的任务列表格式无效');
      tasks = result.filter(task => task.algo_id && Object.hasOwn(names,task.config?.algo))
        .sort((a,b) => Number(finished(a))-Number(finished(b)) || b.created_at-a.created_at);
      if (uncertain && tasks.some(task => task.request_key === uncertain.key)) {
        selected = tasks.find(task => task.request_key === uncertain.key).algo_id;
        message('已核实任务 ' + selected);
        uncertain = null;
      }
      byId('algoUpdated').textContent = '已更新 ' + stamp(Date.now()/1000).slice(-8);
      renderTasks();
    } catch (error) {
      if (rev === version) byId('algoUpdated').textContent = '任务未更新 · ' + error.message;
    } finally {
      if (rev === version) { reading = false; lock(); }
    }
  }
  byId('algoCommit').onclick = async () => {
    if (writing || !pending) return;
    const {method, body} = pending;
    modal.close();
    if (!binding() || JSON.stringify(body.account) !== JSON.stringify(identity(binding()))) {
      message('账号绑定已变化，请重新选择。',true);
      return;
    }
    const submitting = method === 'submit';
    if (submitting) {
      const {request_key, ...params} = body;
      uncertain = {signature:JSON.stringify(params), key:request_key};
    }
    writing = true;
    ++version;
    reading = false;
    lock();
    message('正在提交请求…');
    try {
      const result = await apiCall(method, body);
      if (submitting) {
        if (typeof result !== 'string' || !result) throw new Error('未返回任务编号');
        selected = result;
        uncertain = null;
        byId('algoFilter').value = 'all';
        message('已提交算法任务 ' + result);
      } else {
        message(actionNames[method]+'请求已返回 · '+ statusText(result?.status));
      }
    } catch (error) {
      message((error.status ? '操作失败，' : '请求结果待核实，请先检查任务列表。') + error.message, true);
    } finally {
      writing = false;
      lock();
      refresh();
    }
  };
  function changeAccount() {
    ++version;
    reading = false;
    lastAccount = account.value;
    if (lastAccount) sessionStorage.setItem('cfquant.algo.account', lastAccount);
    tasks = [];
    selected = '';
    byId('algoUpdated').textContent = '';
    byId('algoList').lastMarkup = null;
    byId('algoFilter').value = 'all';
    form.reset();
    estimate();
    message();
    renderTasks();
    lock();
    refresh();
  }
  function activate() {
    clearInterval(timer);
    if (!visible()) {
      if (document.body.dataset.view !== 'algorithms') modal.close();
      return;
    }
    const options = accounts();
    const current = lastAccount || sessionStorage.getItem('cfquant.algo.account') || selectedAccountInfo().accountKey;
    account.replaceChildren(...options.map(row => new Option(accountLabel(row),row.accountKey)));
    if (options.some(row => row.accountKey === current)) account.value = current;
    if (lastAccount !== account.value || !account.value) changeAccount();
    else refresh();
    if (byId('algoAuto').checked) timer = setInterval(refresh, 5000);
  }
  account.onchange = changeAccount;
  byId('algoAuto').onchange = activate;
  byId('algoFilter').onchange = renderTasks;
  byId('algoRefresh').onclick = refresh;
  new MutationObserver(activate).observe(document.body,{attributes:true,attributeFilter:['data-view']});
  document.addEventListener('cfquant:authenticated', activate);
  document.addEventListener('visibilitychange',activate);
  window.addEventListener('pagehide', () => clearInterval(timer));
  estimate();
  activate();
})();
