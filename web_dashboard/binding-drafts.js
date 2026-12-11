(() => {
  const storageKey = 'cfquant.binding-draft.v1';
  let busy = false;
  const byId = id => document.getElementById(id);
  function reference() {
    try { return JSON.parse(localStorage.getItem(storageKey) || 'null'); } catch (_) { return null; }
  }
  function update() {
    const saved = reference();
    for (const id of ['resumeBindingDraftBtn', 'bindingDraftBanner']) byId(id).hidden = !saved;
    byId('bindingDraftMessage').textContent = saved
      ? `有一份暂存草稿（${new Date(saved.saved_at * 1000).toLocaleString()}），可恢复继续填写。` : '';
    for (const id of ['saveBindingDraftBtn', 'resumeBindingDraftBtn', 'restoreBindingDraftBtn', 'deleteBindingDraftBtn']) {
      byId(id).disabled = busy;
    }
  }
  async function request(action, draftId, draft) {
    try {
      return await api('/api/account-config/draft', {method: 'POST', body: JSON.stringify({action, draft_id: draftId, draft})});
    } catch (error) {
      if (error.status === 404) error.message = '请重启 Web 服务以加载草稿功能，再暂存当前填写内容。';
      throw error;
    }
  }
  async function run(action) {
    if (busy || state.bindingSaveBusy) return;
    busy = true; update();
    try { await action(); }
    catch (error) { setBindingNotice(`草稿操作失败：${error.message}`, 'error', {autoHide: false}); }
    finally { busy = false; update(); }
  }
  async function save() {
    const form = byId('bindingForm');
    const fields = {};
    form.querySelectorAll('input[id],select[id],textarea[id]').forEach(input => {
      if (['file', 'button', 'submit'].includes(input.type)) return;
      fields[input.id] = {value: input.value, checked: input.checked === true};
    });
    storeBindingPythonRuntimeContext();
    const runtimeChoices = {};
    for (const target of bindingPythonRuntimeTargets()) {
      const key = bindingPythonRuntimeTargetKey(target);
      const cached = state.bindingPythonRuntimeContexts[key];
      if (cached?.choice) runtimeChoices[key] = cached.choice;
    }
    const draft = {schema: 1, fields, accountKey: form.dataset.accountKey || '',
      restartTimes: readBindingQmtRestartTimes(form), runtimeChoices,
      strategyAccountKeys: byId('bindingStrategySettings').legacyAccountKeys || {},
      page: document.querySelector('#bindingNavigation [aria-current="step"]')?.dataset.bindingPage || 'account'};
    const previous = reference();
    const draftId = previous?.draft_id || Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, '0')).join('');
    // Persist the opaque reference first so a successful write can always be recovered.
    localStorage.setItem(storageKey, JSON.stringify({draft_id: draftId, saved_at: Date.now() / 1000}));
    let result;
    try { result = await request('save', draftId, draft); }
    catch (error) {
      // Keep the reference if the response was lost after the server saved it.
      if (error.status && error.status < 500) {
        if (previous) localStorage.setItem(storageKey, JSON.stringify(previous));
        else localStorage.removeItem(storageKey);
      }
      throw error;
    }
    localStorage.setItem(storageKey, JSON.stringify(result));
    form.dataset.draftId = draftId;
    setBindingNotice('已暂存到本机，包含已填写的密码。可关闭窗口或刷新页面，之后点击“恢复草稿”继续填写；尚未应用到 QMT。', 'success', {autoHide: false});
  }
  async function restore() {
    if (state.bindingPythonRuntimeJobId) throw new Error('请等待当前 Python 运行库任务完成后再恢复草稿');
    const saved = reference();
    if (!saved) return;
    const result = await request('load', saved.draft_id);
    if (!result.draft) { localStorage.removeItem(storageKey); throw new Error('暂存草稿已不存在'); }
    const draft = result.draft;
    openBindingDialog({accountKey: draft.accountKey || ''});
    const form = byId('bindingForm');
    for (const input of form.querySelectorAll('input[id],select[id],textarea[id]')) {
      const field = draft.fields[input.id];
      if (!field || ['file', 'button', 'submit'].includes(input.type)) continue;
      input.value = String(field.value ?? '');
      if (['checkbox', 'radio'].includes(input.type)) input.checked = !!field.checked;
    }
    renderBindingQmtRestartTimes(draft.restartTimes || []);
    byId('bindingStrategySettings').legacyAccountKeys = draft.strategyAccountKeys || {};
    syncAdvancedQmtDirField('bindingQmtTradeDir', form.mode.value);
    syncBindingQmtAutoLoginSettingsVisibility();
    syncBindingQmtProxySettings(); syncBindingWebhookSettings(); syncBindingVmSettingsSummary();
    syncQmtStrategyControls('binding'); syncBindingFieldRequirements(); syncBindingMarketDirectories();
    syncBindingAutomationSummary();
    // Re-detect disk state; a restored choice must never imply an applied executor.
    state.bindingPythonRuntimeContext = '';
    state.bindingPythonRuntimeContexts = {};
    state.bindingPythonRuntimeChoice = '';
    state.bindingPythonRuntimeChoiceManual = false;
    state.bindingPythonRuntimeChoiceDirty = false;
    for (const [key, choice] of Object.entries(draft.runtimeChoices || {})) {
      if (['py36', 'py312'].includes(choice)) state.bindingPythonRuntimeContexts[key] = {choice, dirty: true, manual: true};
    }
    form.dataset.draftId = saved.draft_id;
    scheduleBindingPythonRuntimeCheck(0);
    selectBindingPage(['account','environment','login','market','proxy','runtime','webhook','other'].includes(draft.page) ? draft.page : 'account');
    setBindingNotice('已恢复草稿，请继续填写并检查。点击“保存绑定”后才会应用。', 'success', {autoHide: false});
  }
  async function discard(draftId = reference()?.draft_id) {
    if (!draftId) return;
    await request('delete', draftId);
    if (reference()?.draft_id === draftId) localStorage.removeItem(storageKey);
    delete byId('bindingForm').dataset.draftId;
    update();
  }
  window.CfquantBindingDrafts = {
    onOpen() { delete byId('bindingForm').dataset.draftId; update(); },
    async onSaved(draftId) {
      if (!draftId) return;
      try { await discard(draftId); }
      catch (_) { setBindingNotice('绑定已保存，草稿清理失败，可稍后点击“删除草稿”。', 'warn', {autoHide: false}); }
    },
  };
  byId('saveBindingDraftBtn').addEventListener('click', () => run(save));
  for (const id of ['resumeBindingDraftBtn', 'restoreBindingDraftBtn']) byId(id).addEventListener('click', () => run(restore));
  byId('deleteBindingDraftBtn').addEventListener('click', () => run(async () => {
    await discard(); setBindingNotice('已删除暂存草稿，当前表单内容仍保留。', 'success');
  }));
  update();
})();
