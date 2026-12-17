import { registerPlugin, type PluginListenerHandle } from '@capacitor/core';
import { native } from './platform';

export interface MobileRelease { version: string; version_code: number; notes: string; apk: { size: number; sha256: string; url: string } }
export interface UpdateInfo { currentVersion: string; currentVersionCode: number; available: boolean; release?: MobileRelease; mode?: 'full' | 'delta'; downloadSize?: number; message?: string }
export interface UpdateProgress { stage: string; received: number; total: number }
export interface UpdaterBridge {
  check(): Promise<UpdateInfo>; prepare(): Promise<void>; cancel(): Promise<void>;
  install(): Promise<{ needsPermission: boolean }>;
  addListener(event: 'progress', listener: (value: UpdateProgress) => void): Promise<PluginListenerHandle>;
}
const bridge = registerPlugin<UpdaterBridge>('AppUpdater');
export interface UpdateState {
  phase: 'idle' | 'checking' | 'available' | 'current' | 'downloading' | 'ready' | 'installing';
  info: UpdateInfo | null; progress: UpdateProgress | null; error: string; message: string;
}
export class UpdateStore {
  private state: UpdateState = { phase: 'idle', info: null, progress: null, error: '', message: '' };
  private subscribers = new Set<() => void>();
  private listener: Promise<PluginListenerHandle> | null = null;
  constructor(private api: UpdaterBridge = bridge) {}
  subscribe = (fn: () => void) => { this.subscribers.add(fn); return () => { this.subscribers.delete(fn); }; };
  snapshot = () => this.state;
  private patch(value: Partial<UpdateState>) { this.state = { ...this.state, ...value }; this.subscribers.forEach(fn => fn()); }
  private locked() { return ['checking', 'downloading', 'installing'].includes(this.state.phase); }
  async check() {
    if (this.locked()) return;
    this.patch({ phase: 'checking', error: '', message: '', info: null, progress: null });
    try {
      const info = await this.api.check();
      this.patch({ info, phase: info.available ? 'available' : 'current', message: info.message || (info.available ? '' : '已是最新可用版本') });
    } catch (error) { this.patch({ phase: 'idle', error: error instanceof Error ? error.message : '无法检查更新，请稍后重试' }); }
  }
  async prepare() {
    if (this.locked() || !this.state.info?.available) return;
    this.patch({ phase: 'downloading', error: '', message: '', progress: null });
    try {
      this.listener ||= this.api.addListener('progress', progress => this.patch({ progress }));
      await this.listener;
      await this.api.prepare();
      this.patch({ phase: 'ready', message: '更新包已校验，请确认安装。' });
    } catch (error) {
      this.patch({ phase: 'available', error: error instanceof Error ? error.message : '下载未完成，可重试续传' });
    }
  }
  async cancel() {
    try { await this.api.cancel(); } catch { this.patch({ error: '暂时无法取消，请稍候' }); }
  }
  async install() {
    if (this.state.phase !== 'ready') return;
    this.patch({ phase: 'installing', error: '', message: '' });
    try {
      const result = await this.api.install();
      this.patch({ phase: 'ready', message: result.needsPermission ? '请允许 CFQuant 安装应用，返回后点击“继续安装”。' : '已打开系统安装页面，请按系统提示完成更新。', });
    } catch (error) { this.patch({ phase: 'ready', error: error instanceof Error ? error.message : '无法打开安装页面' }); }
  }
}
export const updates = new UpdateStore();
export function checkUpdatesOnLaunch() { if (native && updates.snapshot().phase === 'idle') void updates.check(); }
