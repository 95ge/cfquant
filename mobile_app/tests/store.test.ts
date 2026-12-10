import { describe, expect, it, vi } from 'vitest';
import { Api, ApiError, type Transport } from '../src/platform';
import { RemoteStore } from '../src/store';
import { type Instance, operationReason, resultAvailable, taskRequest, type Task } from '../src/model';

const fixture = (): Instance => ({ id: 'cfi_test', name: '测试部署', note: '', revision: 2, last_seen: Date.now() / 1000, status: 'online',
  permissions: { queries: true, service_control: true, qmt_control: true },
  snapshot: { service_state: 'running', permissions: { queries: true, service_control: true, qmt_control: true },
    capabilities: ['positions', 'restart_cfquant', 'restart_qmt'], bindings: [{ id: 'b1', name: '测试绑定', revision: 'r2', affected_bindings: ['b1', 'b2'] }] } });
const makeTask = (id = 't1'): Task => ({ id, instance_id: 'cfi_test', action: 'restart_cfquant', state: 'queued', created: Date.now() / 1000, updated: Date.now() / 1000, payload: {}, result: {} });
function setup(override?: Transport) {
  const instance = fixture(); const requests: { path: string; body: any; token: string }[] = [];
  let saved = '';
  const vault = { read: vi.fn(async () => saved), save: vi.fn(async (value: string) => { saved = value; }), clear: vi.fn(async () => { saved = ''; }) };
  const send: Transport = async (path, method, token, body) => {
    requests.push({ path, body, token });
    if (override) { const reply = await override(path, method, token, body); if (reply) return reply; }
    const data = path === '/api/auth/login' ? { token: 'test-token', user: { username: 'tester' } }
      : path.endsWith('/instances') ? { instances: [instance] }
      : path.endsWith('/tasks') ? method === 'GET' ? { tasks: [] } : { task: makeTask() }
      : path.endsWith('/audit') ? { events: [] } : { user: { username: 'tester' } };
    return { status: 200, data: { ok: true, ...data } };
  };
  return { store: new RemoteStore(new Api(send), vault), requests, instance, vault, send };
}

describe('remote management contract', () => {
  it('requires fresh heartbeat, both permissions, capability and idle queue', () => {
    const instance = fixture();
    expect(operationReason(instance, 'positions', [], true, false)).toBe('');
    instance.snapshot.permissions!.queries = false;
    expect(operationReason(instance, 'positions', [], true, false)).toContain('权限');
    instance.snapshot.permissions!.queries = true;
    instance.last_seen -= 61;
    expect(operationReason(instance, 'positions', [], true, false)).toContain('离线');
    instance.last_seen += 61;
    expect(operationReason(instance, 'positions', [makeTask()], true, false)).toContain('任务');
    expect(operationReason(instance, 'stop_cfquant', [], true, false)).toContain('不支持');
    expect(operationReason(instance, 'positions', [], false, false)).toContain('刷新');
  });
  it('sends the shared QMT impact and binding revision for server validation', () => {
    const instance = fixture(); const binding = instance.snapshot.bindings![0];
    const request = taskRequest(instance, 'restart_qmt', binding);
    expect(request.confirm).toBe(instance.id);
    expect(request.payload).toEqual({ binding_id: 'b1', binding_revision: 'r2', affected_bindings: ['b1', 'b2'] });
    expect(taskRequest(instance, 'positions', binding, 2).payload).toEqual({ binding_id: 'b1', page: 2, page_size: 50 });
  });
  it('expires query results locally even if the network stops', () => {
    const task = { ...makeTask(), state: 'succeeded', result: { rows: [] } };
    expect(resultAvailable(task)).toBe(true);
    task.updated -= 301;
    expect(resultAvailable(task)).toBe(false);
  });
  it('persists the session without storing account passwords', async () => {
    const { store, vault } = setup(); await store.login('tester', 'private-test-password');
    expect(store.snapshot().phase).toBe('ready');
    expect(vault.save).toHaveBeenCalled();
    expect(JSON.stringify(vault.save.mock.calls)).not.toContain('private-test-password');
    expect(JSON.stringify(store.snapshot())).not.toContain('test-token');
    await store.logout(); expect(store.snapshot().phase).toBe('login'); expect(vault.clear).toHaveBeenCalled();
  });
  it('reconciles ambiguous submissions with the persisted original idempotency key', async () => {
    let attempts = 0;
    const { store, requests, vault } = setup(async (path, method) => {
      if (path.endsWith('/tasks') && method === 'POST' && ++attempts === 1) throw new ApiError('timeout');
      return undefined as never;
    });
    await store.login('tester', 'test'); await store.run('restart_cfquant');
    const pending = store.snapshot().pending;
    expect(pending).not.toBeNull(); expect(store.reason('restart_cfquant')).toContain('尚未确认');
    expect(vault.save.mock.calls.some(([value]) => JSON.parse(value).pending?.request.idempotency_key === pending!.request.idempotency_key)).toBe(true);
    await store.submitPending();
    const posted = requests.filter(r => r.path.endsWith('/tasks') && r.body);
    expect(posted).toHaveLength(2); expect(posted[0].body).toEqual(posted[1].body);
    expect(store.snapshot().pending).toBeNull();
  });
  it('does not execute a confirmation after the target revision changes', async () => {
    const { store, requests, instance } = setup(); await store.login('tester', 'test');
    await store.run('restart_cfquant', undefined, 1, { id: instance.id, revision: 1 });
    expect(store.snapshot().error).toContain('重新确认');
    expect(requests.filter(r => r.path.endsWith('/tasks') && r.body)).toHaveLength(0);
  });
  it('clears session data on authorization expiry', async () => {
    let expired = false;
    const { store, vault } = setup(async path => expired && path.endsWith('/instances') ? { status: 401, data: { ok: false } } : undefined as never);
    await store.login('tester', 'test'); expired = true; await store.refresh();
    expect(store.snapshot().phase).toBe('login'); expect(store.snapshot().instances).toEqual([]);
    expect(vault.clear).toHaveBeenCalled();
  });
  it('ignores a late refresh after logout', async () => {
    let delay = false; let finish: ((value: any) => void) | undefined;
    const { store } = setup(async path => delay && path.endsWith('/instances') ? new Promise(resolve => { finish = resolve; }) : undefined as never);
    await store.login('tester', 'test'); delay = true;
    const pending = store.refresh(); await store.logout();
    finish!({ status: 200, data: { ok: true, instances: [fixture()] } }); await pending;
    expect(store.snapshot().phase).toBe('login'); expect(store.snapshot().instances).toEqual([]);
  });
  it('clears a delayed vault write before logout completes', async () => {
    const { store, vault } = setup();
    const save = vault.save.getMockImplementation()!;
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    vault.save.mockImplementation(async value => { await gate; await save(value); });
    const login = store.login('tester', 'test');
    await vi.waitFor(() => expect(vault.save).toHaveBeenCalled());
    const logout = store.logout();
    release(); await Promise.all([login, logout]);
    expect(await vault.read()).toBe('');
    expect(store.snapshot().phase).toBe('login');
  });
  it('rejects a query when its binding disappears before submission', async () => {
    const { store, instance, requests } = setup();
    await store.login('tester', 'test');
    const binding = instance.snapshot.bindings![0];
    instance.snapshot.bindings = [];
    await store.run('positions', binding);
    expect(store.snapshot().error).toContain('绑定已变化');
    expect(requests.filter(r => r.path.endsWith('/tasks') && r.body)).toHaveLength(0);
  });
  it('preserves an uncertain submission across an offline cold start', async () => {
    let offline = false; let attempts = 0;
    const { store, vault, send, requests } = setup(async (path, method) => {
      if ((path === '/api/me' && offline) || (path.endsWith('/tasks') && method === 'POST' && ++attempts === 1))
        throw new ApiError('network unavailable');
      return undefined as never;
    });
    await store.login('tester', 'test'); await store.run('restart_cfquant');
    const pending = store.snapshot().pending;
    const restored = new RemoteStore(new Api(send), vault);
    offline = true; await restored.restore();
    expect(restored.snapshot().phase).toBe('restoring');
    expect(restored.snapshot().error).toContain('已保留');
    expect(vault.clear).not.toHaveBeenCalled();
    offline = false; await restored.restore();
    expect(restored.snapshot().pending).toEqual(pending);
    await restored.submitPending();
    const submitted = requests.filter(r => r.path.endsWith('/tasks') && r.body);
    expect(submitted[0].body).toEqual(submitted[1].body);
    expect(restored.snapshot().pending).toBeNull();
  });
});
