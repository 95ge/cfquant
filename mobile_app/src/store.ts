import { Api, ApiError, sessionStorage } from './platform';
import { type Action, type Audit, type Binding, type Instance, type Operation, type Permissions, type Task,
  type TaskRequest, type User, operationReason, taskRequest } from './model';

const base = '/api/remote/v1/instances';
type Pending = { instanceId: string; request: TaskRequest };
export interface State {
  phase: 'restoring' | 'login' | 'ready'; user: User | null;
  instances: Instance[]; selected: string; tasks: Task[]; audit: Audit[];
  fresh: boolean; refreshedAt: number; refreshing: boolean; busy: boolean; error: string; notice: string;
  pending: Pending | null;
}
const initial = (): State => ({ phase: 'restoring', user: null, instances: [], selected: '', tasks: [], audit: [],
  fresh: false, refreshedAt: 0, refreshing: false, busy: false, error: '', notice: '', pending: null });
type Vault = typeof sessionStorage;
export class RemoteStore {
  private state = initial();
  private listeners = new Set<() => void>();
  private epoch = 0;
  private loading = false;
  private refreshAgain = false;
  private refreshGeneration = 0;
  private vaultQueue: Promise<void> = Promise.resolve();
  constructor(private api = new Api(), private vault: Vault = sessionStorage) {}
  subscribe = (fn: () => void) => { this.listeners.add(fn); return () => { this.listeners.delete(fn); }; };
  snapshot = () => this.state;
  private patch(value: Partial<State>) { this.state = { ...this.state, ...value }; this.listeners.forEach(fn => fn()); }
  clearMessage = () => this.patch({ error: '', notice: '' });
  selected = () => this.state.instances.find(instance => instance.id === this.state.selected);
  private writeVault(operation: () => Promise<void>) {
    const next = this.vaultQueue.catch(() => undefined).then(operation);
    this.vaultQueue = next;
    return next;
  }
  private persist() {
    const value = JSON.stringify({ token: this.api.token, pending: this.state.pending });
    return this.writeVault(() => this.vault.save(value));
  }
  private async expire(message = '登录已过期，请重新登录') {
    this.epoch++; this.api.token = ''; this.loading = false; this.refreshGeneration++;
    this.state = initial(); this.patch({ phase: 'login', error: message });
    try { await this.writeVault(() => this.vault.clear()); }
    catch { if (this.state.phase === 'login') this.patch({ error: '设备登录记录未能清除，请在系统设置中清除 App 数据后重新登录。' }); }
  }
  private async failure(error: unknown, epoch: number) {
    if (epoch !== this.epoch) return;
    if (error instanceof ApiError && error.status === 401) { await this.expire(); return; }
    this.patch({ error: error instanceof Error ? error.message : '操作未完成，请稍后重试', fresh: false });
  }
  async restore() {
    if (this.state.busy) return;
    const epoch = this.epoch;
    this.patch({ busy: true, error: '' });
    try {
      const raw = await this.vault.read();
      if (epoch !== this.epoch) return;
      if (!raw) { this.patch({ phase: 'login' }); return; }
      const saved = JSON.parse(raw);
      if (typeof saved.token !== 'string' || !saved.token) throw new Error('会话不可用');
      this.api.token = saved.token;
      const { user } = await this.api.request<{ user: User }>('/api/me');
      if (epoch !== this.epoch) return;
      if (user.is_shared) throw new Error('请使用官网个人账号登录');
      this.patch({ phase: 'ready', user, pending: saved.pending || null });
      await this.refresh();
    } catch (error) {
      if (epoch !== this.epoch) return;
      if (error instanceof ApiError && (!error.status || error.status >= 500 || error.status === 429)) {
        this.patch({ phase: 'restoring', error: '暂时无法连接管理服务。登录记录和待核对请求已保留，请恢复网络后重试。' });
      } else await this.expire('请登录官网个人账号，连接你的部署');
    } finally { if (epoch === this.epoch) this.patch({ busy: false }); }
  }
  async login(account: string, password: string) {
    if (this.state.busy) return;
    const epoch = ++this.epoch;
    this.patch({ busy: true, error: '', notice: '' });
    try {
      const response = await this.api.request<{ token: string; user: User }>('/api/auth/login', { account: account.trim(), password });
      if (epoch !== this.epoch) return;
      if (!response.token || response.user.is_shared) throw new Error('请使用正常的官网个人账号');
      this.api.token = response.token;
      await this.persist();
      if (epoch !== this.epoch) return;
      this.patch({ phase: 'ready', user: response.user });
      await this.refresh();
    } catch (error) {
      if (epoch === this.epoch) { this.api.token = ''; this.patch({ error: error instanceof Error ? error.message : '登录失败' }); }
    } finally { if (epoch === this.epoch) this.patch({ busy: false }); }
  }
  async logout() {
    const revoke = this.api.request('/api/auth/logout', {}).catch(() => undefined);
    await this.expire('');
    await revoke;
  }
  select(id: string) {
    if (id === this.state.selected) return;
    this.patch({ selected: id, tasks: [], audit: [], fresh: false, error: '', notice: '' });
    void this.refresh();
  }
  markStale() { this.patch({ fresh: false }); }
  async refresh() {
    if (this.state.phase !== 'ready') return;
    if (this.loading) { this.refreshAgain = true; return; }
    this.loading = true;
    const generation = ++this.refreshGeneration;
    const epoch = this.epoch;
    const selectedAtStart = this.state.selected;
    this.patch({ refreshing: true });
    try {
      const { instances } = await this.api.request<{ instances: Instance[] }>(base);
      if (epoch !== this.epoch) return;
      const selected = instances.some(i => i.id === this.state.selected) ? this.state.selected : instances[0]?.id || '';
      const [tasks, audit] = selected ? await Promise.all([
        this.api.request<{ tasks: Task[] }>(`${base}/${selected}/tasks`),
        this.api.request<{ events: Audit[] }>(`${base}/${selected}/audit`),
      ]) : [{ tasks: [] }, { events: [] }];
      if (epoch !== this.epoch) return;
      if (this.state.selected !== selectedAtStart) { this.refreshAgain = true; return; }
      this.patch({ instances, selected, tasks: tasks.tasks, audit: audit.events, fresh: true, refreshedAt: Date.now() });
    } catch (error) { await this.failure(error, epoch); }
    finally {
      if (generation === this.refreshGeneration) {
        this.loading = false; this.patch({ refreshing: false });
        if (this.refreshAgain && epoch === this.epoch) { this.refreshAgain = false; void this.refresh(); }
      }
    }
  }
  reason(action: Action, binding?: Binding) {
    const instance = this.selected();
    if (!instance) return '请先选择部署';
    if (this.state.pending) return '上次提交结果尚未确认，请先核对提交结果';
    return operationReason(instance, action, this.state.tasks, this.state.fresh && Date.now() - this.state.refreshedAt < 15000, this.state.busy, binding);
  }
  async run(action: Action, binding?: Binding, page = 1, expected?: { id: string; revision: number; bindingRevision?: string }) {
    const instance = this.selected();
    if (!instance) return;
    const reason = this.reason(action, binding);
    const currentBinding = instance.snapshot.bindings?.find(b => b.id === binding?.id);
    if (reason) { this.patch({ error: reason }); return; }
    if ((action === 'restart_qmt' || ['positions', 'orders', 'trades'].includes(action)) && (!currentBinding || currentBinding.enabled === false)) {
      this.patch({ error: '账号绑定已变化，请重新选择后操作' }); return;
    }
    if (expected && (expected.id !== instance.id || expected.revision !== instance.revision ||
      (binding && expected.bindingRevision !== currentBinding?.revision))) {
      this.patch({ error: '部署或绑定信息已变化，请重新确认' }); return;
    }
    const pending = { instanceId: instance.id, request: taskRequest(instance, action, currentBinding, page) };
    this.patch({ pending });
    await this.submitPending();
  }
  async submitPending() {
    const pending = this.state.pending;
    if (!pending || this.state.busy) return;
    const epoch = this.epoch;
    this.patch({ busy: true, error: '', notice: '' });
    try {
      // Persist the idempotency key before sending so a cold start can reconcile the same request.
      await this.persist();
      if (epoch !== this.epoch) return;
      const { task } = await this.api.request<{ task: Task }>(`${base}/${pending.instanceId}/tasks`, pending.request);
      if (epoch !== this.epoch) return;
      this.patch({ pending: null, notice: '任务已提交，正在跟踪执行结果',
        ...(this.state.selected === pending.instanceId ? { tasks: [task, ...this.state.tasks.filter(t => t.id !== task.id)] } : {}) });
      await this.persist();
    } catch (error) {
      if (epoch !== this.epoch) return;
      if (error instanceof ApiError && error.status > 0 && error.status < 500 && error.status !== 408) {
        this.patch({ pending: null }); await this.persist();
        await this.failure(error, epoch);
      } else this.patch({ error: '提交结果尚未确认。请核对提交结果，App 将使用同一请求标识重试。', fresh: false });
    } finally {
      if (epoch === this.epoch) { this.patch({ busy: false }); await this.refresh(); }
    }
  }
  async saveInstance(draft: { name: string; note: string; permissions: Permissions }, original?: Instance) {
    return this.mutate<{ instance: Instance; api_key?: string }>(original ? `${base}/${original.id}` : base,
      original ? { ...draft, revision: original.revision } : { ...draft, enrollment_id: crypto.randomUUID() });
  }
  async manage(instance: Instance, operation: Operation | 'key') {
    return this.mutate<{ instance: Instance; api_key?: string }>(`${base}/${instance.id}${operation === 'delete' ? '' : '/' + operation}`, {}, operation === 'delete' ? 'DELETE' : 'POST');
  }
  private async mutate<T>(path: string, body: unknown, method = 'POST'): Promise<T | undefined> {
    if (this.state.busy) return;
    const epoch = this.epoch;
    this.patch({ busy: true, error: '', notice: '' });
    try {
      const response = await this.api.request<T>(path, body, method);
      if (epoch !== this.epoch) return;
      this.patch({ notice: '已保存' });
      return response;
    } catch (error) {
      await this.failure(error, epoch);
      if (epoch === this.epoch && (!(error instanceof ApiError) || !error.status || error.status >= 500))
        this.patch({ error: '操作结果尚未确认，请刷新并核对当前配置后再操作。' });
    } finally { if (epoch === this.epoch) { this.patch({ busy: false }); await this.refresh(); } }
  }
}
export const store = new RemoteStore();
