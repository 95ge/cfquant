import { useSyncExternalStore } from 'react';
import { native, SITE } from './platform';
import { updates } from './updates';

const stages: Record<string, string> = { downloading_delta: '正在下载增量包', applying: '正在合成新版安装包',
  fallback: '增量更新未完成，正在切换完整包', downloading_full: '正在下载完整安装包', verifying: '正在校验安装包', ready: '更新包已就绪' };
export const sizeLabel = (value: number) => value >= 1024 * 1024 ? `${(value / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(value / 1024)} KB`;
export default function UpdatePanel() {
  const state = useSyncExternalStore(updates.subscribe, updates.snapshot);
  const { phase, info, progress } = state;
  const working = ['checking', 'downloading', 'installing'].includes(phase);
  return <section className="update-panel" aria-label="软件更新"><div className="section-title"><h2>软件更新</h2>{info?.currentVersion && <span>当前 {info.currentVersion}</span>}</div>
    {!native ? <p className="helper">请在 Android App 内检查更新，或前往官网下载最新安装包。</p> : <>
      {info?.available && info.release && <><h3>发现新版本 {info.release.version}</h3><p className="helper">{info.mode === 'delta' ? '增量下载' : '完整包下载'} · {sizeLabel(info.downloadSize || info.release.apk.size)}{info.mode === 'delta' && `，完整包 ${sizeLabel(info.release.apk.size)}`}</p><p className="update-notes">{info.release.notes}</p></>}
      {phase === 'downloading' && <div role="status"><p>{progress ? stages[progress.stage] || '正在处理更新' : '正在准备下载…'}</p><progress aria-label="更新进度" max={progress?.total || 1} value={progress?.total ? progress.received : undefined}/></div>}
      {state.message && <p className="helper" role="status">{state.message}</p>}{state.error && <p className="form-error" role="alert">{state.error}</p>}
      <div className="two-actions">{phase === 'available' ? <button className="primary" onClick={() => void updates.prepare()}>下载更新</button> : phase === 'ready' || phase === 'installing' ? <button className="primary" disabled={working} onClick={() => void updates.install()}>{working ? '正在打开…' : '继续安装'}</button> : phase === 'downloading' ? <button onClick={() => void updates.cancel()}>取消下载</button> : null}
        <button disabled={working} onClick={() => void updates.check()}>{phase === 'checking' ? '正在检查…' : '检查更新'}</button></div>
      <p className="helper">优先下载增量包，失败时自动使用完整包。安装需由安卓系统确认，完成后保留登录和配置。</p>
    </>}<a className="text-button" href={`${SITE}/app`} target="_blank" rel="noreferrer">官网下载与扫码 ↗</a>
  </section>;
}
