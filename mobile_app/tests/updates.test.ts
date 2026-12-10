import { describe, expect, it, vi } from 'vitest';
import { UpdateStore, type UpdateProgress, type UpdaterBridge } from '../src/updates';

function setup() {
  let progress!: (value: UpdateProgress) => void;
  const bridge: UpdaterBridge = {
    check: vi.fn(async () => ({ currentVersion: '0.1.1', currentVersionCode: 2, available: true, mode: 'delta' as const,
      downloadSize: 100, release: { version: '0.1.2', version_code: 3, notes: '修复测试问题', apk: { size: 1000, sha256: 'a'.repeat(64), url: '/test' } } })),
    prepare: vi.fn(async () => {}), cancel: vi.fn(async () => {}), install: vi.fn(async () => ({ needsPermission: false })),
    addListener: vi.fn(async (_event, listener) => { progress = listener; return { remove: async () => {} }; }),
  };
  return { bridge, store: new UpdateStore(bridge), progress: (value: UpdateProgress) => progress(value) };
}
describe('Android update lifecycle', () => {
  it('requires verified download and a separate install action', async () => {
    const { store, bridge } = setup();
    await store.install(); expect(bridge.install).not.toHaveBeenCalled();
    await store.check(); expect(store.snapshot().phase).toBe('available');
    await store.prepare(); expect(store.snapshot().phase).toBe('ready');
    expect(bridge.install).not.toHaveBeenCalled();
    await store.install(); expect(store.snapshot().message).toContain('系统安装页面');
    expect(store.snapshot().phase).toBe('ready'); // Opening Android installer is not installation success.
  });
  it('keeps the verified package available after unknown-source settings', async () => {
    const { store, bridge } = setup();
    vi.mocked(bridge.install).mockResolvedValueOnce({ needsPermission: true });
    await store.check(); await store.prepare(); await store.install();
    expect(store.snapshot().message).toContain('返回后');
    await store.install(); expect(bridge.install).toHaveBeenCalledTimes(2);
  });
  it('shows full-download fallback and prevents concurrent checks during download', async () => {
    const { store, bridge, progress } = setup();
    let finish!: () => void;
    vi.mocked(bridge.prepare).mockImplementation(() => new Promise(resolve => { finish = resolve; }));
    await store.check(); const download = store.prepare();
    await vi.waitFor(() => expect(bridge.prepare).toHaveBeenCalled());
    progress({ stage: 'fallback', received: 0, total: 1000 });
    expect(store.snapshot().progress?.stage).toBe('fallback');
    await store.check(); expect(bridge.check).toHaveBeenCalledTimes(1);
    await store.cancel(); expect(bridge.cancel).toHaveBeenCalled();
    finish(); await download;
  });
  it('does not offer installation after failed or cancelled preparation', async () => {
    const { store, bridge } = setup();
    vi.mocked(bridge.prepare).mockRejectedValue(new Error('已取消更新下载'));
    await store.check(); await store.prepare(); await store.install();
    expect(store.snapshot().phase).toBe('available');
    expect(store.snapshot().error).toContain('取消');
    expect(bridge.install).not.toHaveBeenCalled();
  });
});
