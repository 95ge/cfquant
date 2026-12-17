import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent, type ReactNode } from 'react';
import { App as NativeApp } from '@capacitor/app';
import { native, SITE } from './platform';
import UpdatePanel from './UpdatePanel';
import { checkUpdatesOnLaunch } from './updates';
import { version as appVersion } from '../package.json';
import { store } from './store';
import { type Action, type Binding, type Instance, type Operation, type Permissions, type Task,
  activeTask, emptyPermissions, isQuery, label, resultAvailable } from './model';

const paths: Record<string, string> = {
  server: 'M4 3h16v7H4zM4 14h16v7H4zM7 6h.01M7 17h.01M15 6h2M15 17h2',
  grid: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  clock: 'M12 8v4l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
  user: 'M20 21v-2a6 6 0 0 0-6-6h-4a6 6 0 0 0-6 6v2M16 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  refresh: 'M20 4v6h-6M4 20v-6h6M5 8a8 8 0 0 1 13-3l2 5M4 14l2 5a8 8 0 0 0 13-3',
  plus: 'M12 5v14M5 12h14', back: 'm15 5-7 7 7 7', next: 'm9 5 7 7-7 7', close: 'm6 6 12 12M6 18 18 6',
  search: 'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14M15 15l6 6',
  settings: 'M4 7h16M4 17h16M8 4v6M16 14v6', shield: 'm12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6zM8 12l3 3 5-6',
  play: 'm8 5 11 7-11 7z', stop: 'M6 6h12v12H6z', check: 'm5 12 4 4L19 6', logout: 'M9 4H4v16h5M10 12h11m-4-4 4 4-4 4',
};
function Icon({ name, size = 20 }: { name: string; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name] || paths.server}/></svg>;
}
function Badge({ value = 'unknown' }: { value?: string }) {
  return <span className={`badge ${['online', 'ready', 'succeeded', 'logged_in', 'running'].includes(value) ? 'positive' : ['failed', 'offline', 'outcome_unknown', 'login_failed'].includes(value) ? 'negative' : 'neutral'}`}><i/>{label(value)}</span>;
}
function time(value: number) { return value ? new Date(value * 1000).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : '尚未上报'; }
function Sheet({ title, children, close }: { title: string; children: ReactNode; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return <dialog className="sheet" ref={dialog} onCancel={event => { event.preventDefault(); close(); }} aria-label={title}>
    <div className="sheet-handle"/><header><h2>{title}</h2><button className="icon-button" onClick={close} aria-label="关闭"><Icon name="close"/></button></header>
    <div className="sheet-body">{children}</div>
  </dialog>;
}
function Empty({ title, children }: { title: string; children: ReactNode }) {
  return <div className="empty"><span className="empty-icon"><Icon name="server" size={28}/></span><h3>{title}</h3><p>{children}</p></div>;
}
type Modal = { kind: 'edit'; original?: Instance } | { kind: 'key'; value: string } |
  { kind: 'confirm'; instance: Instance; action: Action | Operation; binding?: Binding } | { kind: 'result'; id: string };

export default function App() {
  const state = useSyncExternalStore(store.subscribe, store.snapshot);
  const [tab, setTab] = useState<'deployments' | 'tasks' | 'account'>('deployments');
  const [detail, setDetail] = useState(false);
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [audit, setAudit] = useState(false);
  const [modal, setModal] = useState<Modal | null>(null);
  const selected = store.selected();
  const modalRef = useRef(modal); modalRef.current = modal;
  const detailRef = useRef(detail); detailRef.current = detail;
  const tabRef = useRef(tab); tabRef.current = tab;
  const foreground = useRef(true);

  useEffect(() => {
    void store.restore();
    checkUpdatesOnLaunch();
    const sync = () => { if (!document.hidden && foreground.current) void store.refresh(); };
    const visibility = () => { if (document.hidden) { store.markStale(); setModal(null); } else sync(); };
    const timer = window.setInterval(sync, 5000);
    document.addEventListener('visibilitychange', visibility);
    const lifecycle = native ? NativeApp.addListener('appStateChange', ({ isActive }) => {
      foreground.current = isActive;
      if (isActive) sync(); else { store.markStale(); setModal(null); }
    }) : null;
    const back = native ? NativeApp.addListener('backButton', () => {
      if (modalRef.current) setModal(null);
      else if (detailRef.current) setDetail(false);
      else if (tabRef.current !== 'deployments') setTab('deployments');
      else void NativeApp.minimizeApp();
    }) : null;
    return () => { clearInterval(timer); document.removeEventListener('visibilitychange', visibility);
      void lifecycle?.then(listener => listener.remove()); void back?.then(listener => listener.remove()); };
  }, []);
  useEffect(() => { if (state.phase !== 'ready') { setModal(null); setDetail(false); setTab('deployments'); } }, [state.phase]);
  useEffect(() => { if (!selected) setDetail(false); }, [selected?.id]);

  const run = (action: Action, binding?: Binding) => {
    if (!selected) return;
    if (isQuery(action)) { void store.run(action, binding); setTab('tasks'); setAudit(false); }
    else setModal({ kind: 'confirm', action, instance: structuredClone(selected), binding: binding ? structuredClone(binding) : undefined });
  };
  const presentKey = (value: string, source: Modal | null) => {
    if (modalRef.current === source && foreground.current && !document.hidden && store.snapshot().phase === 'ready')
      setModal({ kind: 'key', value });
  };
  const showKey = async (instance: Instance) => {
    const source = modalRef.current;
    const response = await store.manage(instance, 'key');
    if (response?.api_key) presentKey(response.api_key, source);
  };
  const closeModal = () => setModal(null);

  if (state.phase === 'restoring') return <div className="phone boot"><span className="brand-mark">cf</span><h1>CFQuant</h1><p role="status">{state.error || '正在恢复连接…'}</p>{state.error && <button className="primary" disabled={state.busy} onClick={() => void store.restore()}>{state.busy ? '正在连接…' : '重新连接'}</button>}</div>;
  if (state.phase === 'login') return <Login busy={state.busy} error={state.error}/>;

  const visible = state.instances.filter(i => `${i.name} ${i.note}`.toLowerCase().includes(search.toLowerCase()) && (filter === 'all' || (filter === 'online' ? i.status === 'online' : i.status !== 'online')));
  return <div className="phone">
    <header className="app-header">
      <div className="header-identity">{detail && tab === 'deployments' ? <button className="icon-button" aria-label="返回部署列表" onClick={() => setDetail(false)}><Icon name="back"/></button> : <span className="brand-mark small">cf</span>}
        <div><span className="eyebrow">CFQUANT · 远程管理</span><h1>{tab === 'account' ? '我的' : tab === 'tasks' ? '任务记录' : detail ? '部署详情' : '我的部署'}</h1></div></div>
      <div className="header-actions"><button className={`icon-button ${state.refreshing ? 'syncing' : ''}`} aria-label="刷新状态" disabled={state.refreshing} onClick={() => { store.clearMessage(); void store.refresh(); }}><Icon name="refresh"/></button>
        {tab === 'deployments' && <button className="icon-button" aria-label={detail ? '部署设置' : '添加部署'} onClick={() => setModal({ kind: 'edit', original: detail ? selected : undefined })}><Icon name={detail ? 'settings' : 'plus'}/></button>}</div>
    </header>
    <main id="app" key={`${tab}-${detail}-${state.selected}`}>
      {(state.error || state.notice) && <div className={`notice ${state.error ? 'error' : ''}`} role="status"><span>{state.error || state.notice}</span><button className="icon-button" onClick={store.clearMessage} aria-label="关闭提示"><Icon name="close" size={16}/></button></div>}
      {state.pending && <div className="pending-banner"><strong>有一项提交需要核对</strong><p>{label(state.pending.request.action)} · 不会创建重复请求</p><button disabled={state.busy} onClick={() => void store.submitPending()}>核对提交结果</button></div>}
      {!state.fresh && <p className="stale-note" role="status">{state.refreshing ? '正在同步部署状态…' : '当前显示上次同步状态，控制操作暂不可用。'}</p>}

      {tab === 'deployments' && !detail && <>
        <section className="fleet-summary"><div><span>已接入部署</span><strong>{state.instances.length}<small>套</small></strong></div><div className="fleet-online"><i/>{state.instances.filter(i => i.status === 'online').length} 套在线</div></section>
        <label className="search"><Icon name="search"/><input aria-label="搜索部署" value={search} onChange={e => setSearch(e.target.value)} placeholder="搜索部署名称或备注"/></label>
        <div className="segments" aria-label="部署筛选">{[['all', '全部'], ['online', '在线'], ['attention', '待关注']].map(([value, title]) => <button key={value} aria-pressed={filter === value} onClick={() => setFilter(value)}>{title}</button>)}</div>
        {!state.instances.length ? <Empty title={state.refreshing ? '正在加载部署' : '连接你的第一套 CFQuant'}>点击右上角添加部署，将生成的项目密钥填写到本地「系统设置 → 官网远程管理」。</Empty> : !visible.length ? <Empty title="暂无匹配的部署">试试其他名称或筛选条件。</Empty> : <div className="deployments">{visible.map(instance => <button className="deployment" key={instance.id} onClick={() => { store.select(instance.id); setDetail(true); }}>
          <div className="deployment-top"><span className="deployment-icon"><Icon name="server" size={23}/></span><div className="grow"><h2>{instance.name}</h2><p>{instance.note || 'CFQuant 本地部署'}</p></div><Icon name="next" size={17}/></div>
          <div className="deployment-status"><Badge value={state.fresh ? instance.status : 'unknown'}/><span>{label(instance.snapshot?.service_state)}</span></div>
          <div className="deployment-foot"><span>{instance.snapshot?.bindings?.length || 0} 个绑定账号</span><time>{time(instance.last_seen)}</time></div>
        </button>)}</div>}
        <p className="sync-caption">{state.refreshedAt ? `同步于 ${new Date(state.refreshedAt).toLocaleTimeString('zh-CN')} · 前台每 5 秒刷新` : '等待首次同步'}</p>
      </>}

      {tab === 'deployments' && detail && selected && <>
        <section className="service-overview"><div className="service-top"><span className="eyebrow">本地服务</span><Badge value={state.fresh ? selected.status : 'unknown'}/></div><h2>{selected.name}</h2><p>{selected.note || 'CFQuant 本地部署'}</p><div className="service-state"><strong>{label(selected.snapshot.service_state)}</strong><span>v{selected.snapshot.version || '待上报'}</span></div><div className="service-controls">{(['start_cfquant', 'restart_cfquant', 'stop_cfquant'] as Action[]).map(action => <button key={action} disabled={!!store.reason(action)} title={store.reason(action)} onClick={() => run(action)}><Icon name={action === 'start_cfquant' ? 'play' : action === 'stop_cfquant' ? 'stop' : 'refresh'} size={18}/>{label(action)}</button>)}</div></section>
        <div className="section-title"><h2>绑定账号</h2><span>{selected.snapshot.bindings?.length || 0} 个</span></div>
        {!selected.snapshot.bindings?.length ? <Empty title="尚未收到账号状态">在本地 CFQuant 完成账号绑定并开启远程管理，状态会自动同步到这里。</Empty> : selected.snapshot.bindings.map(binding => <section className="binding" key={binding.id}>
          <div className="binding-title"><div><h3>{binding.name}</h3><p>{binding.account_masked || '账号已隐藏'} · {binding.account_type || 'STOCK'}</p></div><Badge value={binding.enabled === false ? 'disabled' : binding.bridge_state}/></div>
          <dl className="binding-health"><div><dt>QMT</dt><dd>{label(binding.qmt_state)}</dd></div><div><dt>登录状态</dt><dd>{label(binding.login_state)}</dd></div><div><dt>运行模式</dt><dd>{binding.mode || '待上报'}</dd></div></dl>
          {binding.login_message && <p className="helper">{binding.login_message}</p>}
          <div className="query-actions">{(['positions', 'orders', 'trades'] as Action[]).map(action => <button key={action} disabled={!!store.reason(action, binding)} title={store.reason(action, binding)} onClick={() => run(action, binding)}>{label(action)}</button>)}</div>
          <button className="text-button" disabled={!!store.reason('restart_qmt', binding)} title={store.reason('restart_qmt', binding)} onClick={() => run('restart_qmt', binding)}><Icon name="refresh" size={15}/>重启 QMT</button>
        </section>)}
        <p className="helper">启停 CFQuant 服务会保留 QMT；重启 QMT 会中断对应账号的登录与连接。</p>
      </>}

      {tab === 'tasks' && <>
        <label className="field"><span>当前部署</span><select aria-label="任务所属部署" value={state.selected} onChange={e => store.select(e.target.value)}>{!state.instances.length && <option value="">暂无部署</option>}{state.instances.map(i => <option key={i.id} value={i.id}>{i.name}</option>)}</select></label>
        <div className="segments"><button aria-pressed={!audit} onClick={() => setAudit(false)}>任务进度</button><button aria-pressed={audit} onClick={() => setAudit(true)}>操作记录</button></div>
        {audit ? !state.audit.length ? <Empty title="暂无操作记录">项目配置和远程操作会在这里留痕。</Empty> : <div className="task-list">{state.audit.map((event, index) => <article className="task" key={`${event.created}-${index}`}><span className="task-icon"><Icon name="shield"/></span><div className="grow"><h3>{label(event.action)}</h3><time>{time(event.created)}</time></div><Badge value={event.outcome}/></article>)}</div> : !state.tasks.length ? <Empty title="还没有远程任务">在部署详情中查询账号数据或控制服务，执行进度会显示在这里。</Empty> : <div className="task-list">{state.tasks.map(task => <article className="task" key={task.id}>
          <span className={`task-icon ${task.state === 'succeeded' ? 'success' : ''}`}><Icon name={task.state === 'succeeded' ? 'check' : 'clock'}/></span><div className="grow"><div className="task-top"><h3>{label(task.action)}</h3><Badge value={task.state}/></div><time>{time(task.created)}</time>{task.progress && <p>{task.progress}</p>}{task.error_code && <p className="error-copy">{task.error_code}</p>}
          {isQuery(task.action) && task.state === 'succeeded' && (resultAvailable(task) ? <button className="text-button" onClick={() => setModal({ kind: 'result', id: task.id })}>查看查询结果 <Icon name="next" size={15}/></button> : <p className="helper">结果已过期，请重新查询</p>)}</div>
        </article>)}</div>}
        <p className="helper">任务已提交表示请求已接收；执行状态以本地返回结果为准。查询结果保留 5 分钟。</p>
      </>}

      {tab === 'account' && <>
        <section className="profile"><span className="profile-avatar"><Icon name="user" size={28}/></span><h2>{state.user?.display_name || state.user?.username}</h2><p>CFQuant 官网个人账号</p></section>
        <div className="account-rows"><div><span>管理服务</span><strong>cfquant.org</strong></div><div><span>App 版本</span><strong>{appVersion}</strong></div><div><span>连接方式</span><strong>官网远程管理</strong></div></div>
        <UpdatePanel/>
        <section className="connection-guide"><h2>如何接入本地部署</h2><ol><li>在「部署」中添加项目并取得项目密钥。</li><li>打开本地「系统设置 → 官网远程管理」，填写密钥并启用连接。</li><li>在本地与官网分别授权所需操作，等待代理上线。</li></ol><a href={`${SITE}/remote.html`} target="_blank" rel="noreferrer">打开官网部署管理 ↗</a></section>
        <p className="helper">Android 登录会话加密保存在设备中，账号密码不保存。App 进入后台时暂停状态刷新。</p>
        <button className="logout-button" onClick={() => void store.logout()}><Icon name="logout"/>退出登录</button>
      </>}
    </main>
    <nav className="tabbar" aria-label="主要导航">{([['deployments', '部署', 'grid'], ['tasks', '任务', 'clock'], ['account', '我的', 'user']] as const).map(([value, title, icon]) => <button key={value} aria-current={tab === value ? 'page' : undefined} onClick={() => { setTab(value); if (value === 'deployments') setDetail(false); }}><span><Icon name={icon}/></span>{title}{value === 'tasks' && state.tasks.some(activeTask) && <i className="task-dot"/>}</button>)}</nav>
    {modal?.kind === 'edit' && <InstanceEditor original={modal.original} close={closeModal}
      showKey={value => presentKey(value, modal)} busy={state.busy} error={state.error}
      reveal={() => { if (modal.original) void showKey(modal.original); }} manage={action => modal.original && setModal({ kind: 'confirm', instance: structuredClone(modal.original), action })}/>}
    {modal?.kind === 'key' && <KeySheet value={modal.value} close={closeModal}/>}
    {modal?.kind === 'confirm' && <ConfirmSheet {...modal} busy={state.busy} error={state.error} close={closeModal} showKey={value => presentKey(value, modal)}/>}
    {modal?.kind === 'result' && <ResultSheet task={state.tasks.find(t => t.id === modal.id)} instance={selected} close={closeModal} next={(task, page) => { const binding = selected?.snapshot.bindings?.find(b => b.id === task.payload.binding_id); void store.run(task.action, binding, page); closeModal(); }}/>}
  </div>;
}

function Login({ busy, error }: { busy: boolean; error: string }) {
  const [showUpdates, setShowUpdates] = useState(false);
  const [account, setAccount] = useState('');
  const [password, setPassword] = useState('');
  const submit = (event: FormEvent) => { event.preventDefault(); const secret = password; setPassword(''); void store.login(account, secret); };
  return <div className="phone login"><div className="login-brand"><span className="brand-mark">cf</span><strong>cfquant</strong><span>远程管理</span></div><main className="login-content">
    <span className="eyebrow">YOUR CFQUANT, CONNECTED</span><h1>本地运行，<br/>随时掌握。</h1><p className="login-intro">查看部署状态、查询账户数据，<br/>在手机上管理你的 CFQuant。</p>
    <div className="login-feature"><Icon name="shield"/><span>沿用官网账号与远程操作权限</span></div>
    <form onSubmit={submit}><label className="field"><span>官网账号</span><input required autoComplete="username" value={account} onChange={e => setAccount(e.target.value)} placeholder="用户名、手机号或邮箱"/></label><label className="field"><span>密码</span><input required type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} placeholder="请输入官网密码"/></label>
      {error && <p className="form-error" role="alert">{error}</p>}<button className="primary full" disabled={busy}>{busy ? '正在登录…' : '登录并连接'}<Icon name="next" size={18}/></button>
    </form><a className="login-help" href={`${SITE}/login`} target="_blank" rel="noreferrer">注册或管理官网账号 ↗</a>
  </main><footer className="login-footer">CFQuant Mobile <button className="text-button" onClick={() => setShowUpdates(true)}>检查更新 · {appVersion}</button></footer>{showUpdates && <Sheet title="软件更新" close={() => setShowUpdates(false)}><UpdatePanel/></Sheet>}</div>;
}

function PermissionFields({ value, change }: { value: Permissions; change: (value: Permissions) => void }) {
  return <fieldset className="permissions"><legend>官网允许的操作</legend>{([['queries', '账户查询', '查看持仓、委托和成交'], ['service_control', 'CFQuant 启停', '启动、停止、重启服务'], ['qmt_control', 'QMT 重启', '重启指定绑定的 QMT']] as const).map(([key, title, help]) => <label key={key}><input type="checkbox" checked={value[key]} onChange={e => change({ ...value, [key]: e.target.checked })}/><span>{title}<small>{help}</small></span></label>)}</fieldset>;
}
function InstanceEditor({ original, close, showKey, busy, error, reveal, manage }: { original?: Instance; close: () => void; showKey: (value: string) => void; busy: boolean; error: string; reveal: () => void; manage: (action: Operation) => void }) {
  const [name, setName] = useState(original?.name || '');
  const [note, setNote] = useState(original?.note || '');
  const [permissions, setPermissions] = useState(original?.permissions || emptyPermissions());
  const submit = async (event: FormEvent) => {
    event.preventDefault(); const response = await store.saveInstance({ name: name.trim(), note: note.trim(), permissions }, original);
    if (response) { if (response.api_key) showKey(response.api_key); else close(); }
  };
  return <Sheet title={original ? '部署设置' : '添加部署'} close={close}><form onSubmit={submit} className="stack">
    <label className="field"><span>部署名称</span><input required maxLength={160} value={name} onChange={e => setName(e.target.value)} placeholder="例如：办公室交易主机"/></label>
    <label className="field"><span>备注</span><textarea maxLength={500} value={note} onChange={e => setNote(e.target.value)} placeholder="位置、用途或识别说明"/></label>
    <PermissionFields value={permissions} change={setPermissions}/><p className="helper">操作需同时获得本地与官网授权。添加后，请把项目密钥填写到本地的远程管理设置。</p>
    {error && <p className="form-error" role="alert">{error}</p>}<button className="primary full" disabled={busy}>{busy ? '正在保存…' : original ? '保存部署设置' : '添加并获取密钥'}</button>
  </form>{original && <div className="advanced-actions"><button disabled={busy || !original.key?.can_reveal} onClick={reveal}>查看项目密钥</button><button disabled={busy} onClick={() => manage('rotate')}>轮换密钥</button><button disabled={busy} onClick={() => manage('revoke')}>撤销接入</button><button className="danger-text" disabled={busy} onClick={() => manage('delete')}>删除部署</button></div>}</Sheet>;
}
function KeySheet({ value, close }: { value: string; close: () => void }) {
  const [visible, setVisible] = useState(false);
  const [message, setMessage] = useState('');
  return <Sheet title="项目接入密钥" close={close}><div className="stack"><p>在本地 CFQuant 的「系统设置 → 官网远程管理」中粘贴此密钥，启用接入并配置权限。</p><label className="field"><span>项目 API Key</span><input readOnly type={visible ? 'text' : 'password'} value={value} autoComplete="off" spellCheck={false}/></label><div className="two-actions"><button onClick={() => setVisible(!visible)}>{visible ? '隐藏密钥' : '显示密钥'}</button><button className="primary" onClick={async () => { try { await navigator.clipboard.writeText(value); setMessage('已复制，请在本地粘贴'); } catch { setMessage('复制不可用，请显示密钥后长按复制'); } }}>复制密钥</button></div><p role="status" className="helper">{message || '关闭此窗口或进入后台后，页面会清除密钥明文。'}</p><button className="full" onClick={close}>完成</button></div></Sheet>;
}
function ConfirmSheet({ instance, action, binding, busy, error, close, showKey }: { instance: Instance; action: Action | Operation; binding?: Binding; busy: boolean; error: string; close: () => void; showKey: (value: string) => void }) {
  const [confirmation, setConfirmation] = useState('');
  const manage = ['rotate', 'revoke', 'delete'].includes(action);
  const affected = instance.snapshot.bindings?.filter(b => binding?.affected_bindings?.includes(b.id)) || [];
  const descriptions: Partial<Record<Action | Operation, string>> = {
    rotate: '原密钥将立即失效。请将新密钥更新到本地部署，恢复代理连接。', revoke: '撤销后停止远程接入，本地 QMT 不受此操作停止。', delete: '此部署将从账号中删除，接入密钥立即失效。', restart_qmt: '将重启下方账号共用的 QMT，期间登录和交易连接会暂时中断。',
  };
  const submit = async (event: FormEvent) => {
    event.preventDefault(); if (confirmation !== instance.name || busy) return;
    if (manage) { const response = await store.manage(instance, action as Operation); if (response?.api_key) showKey(response.api_key); else if (response) close(); }
    else { await store.run(action as Action, binding, 1, { id: instance.id, revision: instance.revision, bindingRevision: binding?.revision }); if (!store.snapshot().error) close(); }
  };
  return <Sheet title={label(action) || action} close={close}><form onSubmit={submit} className="stack"><p>{descriptions[action] || '此操作影响 CFQuant 业务服务，QMT 进程保持运行。'}</p><div className="confirm-target"><span>目标部署</span><strong>{instance.name}</strong>{action === 'restart_qmt' && <><span>受影响账号</span>{affected.map(b => <p key={b.id}>{b.name} · {b.account_masked}</p>)}</>}</div><label className="field"><span>输入部署名称以确认</span><input autoComplete="off" value={confirmation} onChange={e => setConfirmation(e.target.value)} placeholder={instance.name}/></label>{error && <p role="alert" className="form-error">{error}</p>}<button className={['delete', 'revoke', 'stop_cfquant'].includes(action) ? 'danger full' : 'primary full'} disabled={busy || confirmation !== instance.name}>{busy ? '正在提交…' : `确认${label(action)}`}</button><button className="full" type="button" onClick={close}>取消</button></form></Sheet>;
}
const columns: Record<string, string> = { stock_code: '证券代码', stock_name: '证券名称', volume: '持仓数量', can_use_volume: '可用数量', market_value: '市值', open_price: '开仓价格', avg_price: '成本均价', profit: '盈亏', order_id: '委托编号', order_volume: '委托数量', order_status: '委托状态', price: '价格', traded_volume: '成交数量', traded_price: '成交均价', traded_id: '成交编号', traded_amount: '成交金额', order_time: '委托时间', traded_time: '成交时间', strategy_name: '策略名称', order_remark: '委托备注', status_msg: '状态说明' };
const orderStates: Record<string, string> = { 48: '未报', 49: '待报', 50: '已报', 51: '已报待撤', 52: '部成待撤', 53: '部撤', 54: '已撤', 55: '部成', 56: '已成', 57: '废单', 255: '未知' };
function ResultSheet({ task, instance, close, next }: { task?: Task; instance?: Instance; close: () => void; next: (task: Task, page: number) => void }) {
  return <Sheet title={`${task ? label(task.action) : '查询'}结果`} close={close}>{!task || !resultAvailable(task) ? <Empty title="结果已过期">返回部署详情重新查询，获取最新数据。</Empty> : <div className="stack"><p className="helper">{instance?.name} · {time(task.updated)} · 第 {task.result.page || 1} 页</p>{!task.result.rows?.length ? <Empty title="暂无数据">本次查询未返回记录。</Empty> : task.result.rows.map((row, index) => <article className="result-row" key={index}><h3>{String(row.stock_name || row.stock_code || `记录 ${index + 1}`)}<small>{row.stock_name ? String(row.stock_code || '') : ''}</small></h3><dl>{Object.entries(row).filter(([key]) => key !== 'stock_name').map(([key, value]) => <div key={key}><dt>{columns[key] || key}</dt><dd>{key === 'order_status' ? `${orderStates[String(value)] || '状态码'} (${value})` : typeof value === 'object' ? JSON.stringify(value) : String(value ?? '—')}</dd></div>)}</dl></article>)}<div className="two-actions"><button disabled={(task.result.page || 1) <= 1 || !!store.reason(task.action)} onClick={() => next(task, (task.result.page || 1) - 1)}>上一页</button><button disabled={!task.result.has_more || !!store.reason(task.action)} onClick={() => next(task, (task.result.page || 1) + 1)}>下一页</button></div></div>}</Sheet>;
}
