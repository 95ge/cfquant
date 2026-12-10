import { test, expect, type Page } from '@playwright/test';
import { mkdirSync } from 'node:fs';

async function app(page: Page) {
  const errors: string[] = []; page.on('pageerror', error => errors.push(error.message));
  const sent: { path: string; body: any }[] = [];
  const tasks: any[] = [];
  const instance = { id: 'cfi_' + 'a'.repeat(32), name: '办公室交易主机', note: '主策略 · 工作日运行', revision: 1, status: 'online', last_seen: Date.now()/1000,
    permissions: { queries: true, service_control: true, qmt_control: true }, key: { can_reveal: true, prefix: 'cfqr_test' },
    snapshot: { service_state: 'running', version: '0.2.91', permissions: { queries: true, service_control: true, qmt_control: true },
      capabilities: ['positions', 'orders', 'trades', 'start_cfquant', 'stop_cfquant', 'restart_cfquant', 'restart_qmt'],
      bindings: [{ id: 'b1', name: '策略账户', account_masked: '****2368', account_type: 'STOCK', mode: 'lite', bridge_state: 'ready', qmt_state: 'running', login_state: 'logged_in', revision: 'r1', affected_bindings: ['b1', 'b2'] },
        { id: 'b2', name: '同终端账户', account_masked: '****5890', account_type: 'STOCK', mode: 'lite', bridge_state: 'ready', qmt_state: 'running', login_state: 'logged_in', revision: 'r1', affected_bindings: ['b1', 'b2'] }] } };
  const instances = [instance, { ...structuredClone(instance), id: 'cfi_' + 'b'.repeat(32), name: '家庭备用主机', note: '备用部署', status: 'offline', last_seen: Date.now()/1000-3600, snapshot: { ...instance.snapshot, service_state: 'stopped', bindings: [] } }];
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname;
    const body = route.request().postDataJSON();
    if (body) sent.push({ path, body });
    let data: object;
    if (path === '/api/auth/login') data = { token: 'synthetic-token', user: { username: '测试用户' } };
    else if (path === '/api/auth/logout') data = {};
    else if (path.endsWith('/instances')) data = { instances };
    else if (path.endsWith('/tasks')) {
      if (body) { const task = { id: 'task-' + tasks.length, instance_id: instance.id, action: body.action, state: 'queued', created: Date.now()/1000, updated: Date.now()/1000, payload: body.payload, result: {} }; tasks.unshift(task); data = { task }; }
      else data = { tasks };
    } else if (path.endsWith('/audit')) data = { events: [] };
    else if (path.endsWith('/key')) data = { api_key: 'cfqr_synthetic-project-key', instance };
    else if (path.endsWith(instance.id)) data = { instance: { ...instance, ...body } };
    else return route.fulfill({ status: 404, json: { ok: false, error: 'Unexpected test endpoint' } });
    return route.fulfill({ json: { ok: true, ...data } });
  });
  await page.goto('/');
  await page.getByLabel('官网账号', { exact: true }).fill('tester');
  await page.getByLabel('密码', { exact: true }).fill('synthetic-password');
  await page.getByRole('button', { name: '登录并连接' }).click();
  await expect(page.getByRole('button', { name: /办公室交易主机/ })).toBeVisible();
  return { instance, instances, tasks, sent, errors };
}

test('mobile layouts, details, confirmation and shared-QMT scope', async ({ page }) => {
  const { sent, errors } = await app(page);
  mkdirSync('artifacts/screenshots', { recursive: true });
  for (const width of [320, 390, 414, 768]) {
    await page.setViewportSize({ width, height: 844 });
    expect(await page.locator('.phone').evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(await page.locator('#app').evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: 'artifacts/screenshots/deployments.png' });
  await page.getByRole('button', { name: /办公室交易主机/ }).click();
  await page.screenshot({ path: 'artifacts/screenshots/deployment-detail.png' });
  await page.getByRole('button', { name: '重启 QMT', exact: true }).first().click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('同终端账户');
  await expect(dialog.getByRole('button', { name: '确认重启 QMT' })).toBeDisabled();
  await dialog.getByLabel('输入部署名称以确认').fill('办公室交易主机');
  await page.screenshot({ path: 'artifacts/screenshots/confirm-qmt.png' });
  await dialog.getByRole('button', { name: '确认重启 QMT' }).click();
  await expect(dialog).not.toBeVisible();
  const command = sent.find(item => item.body.action === 'restart_qmt')!.body;
  expect(command.payload.affected_bindings).toEqual(['b1', 'b2']);
  expect(command.payload.binding_revision).toBe('r1');
  expect(command.confirm).toMatch(/^cfi_/);
  await expect(page.getByRole('button', { name: '重启服务', exact: true })).toBeDisabled();
  expect(errors).toEqual([]);
});

test('query task result, expiry and disabled offline controls', async ({ page }) => {
  const { tasks, errors } = await app(page);
  await page.getByRole('button', { name: /办公室交易主机/ }).click();
  await page.getByRole('button', { name: '持仓', exact: true }).first().click();
  await expect(page.getByRole('heading', { name: '任务记录', exact: true })).toBeVisible();
  await expect(page.getByText('等待执行', { exact: true })).toBeVisible();
  tasks[0].state = 'succeeded'; tasks[0].result = { rows: [{ stock_code: '600000.SH', stock_name: '测试证券', volume: 100 }], page: 1, has_more: false };
  await page.getByRole('button', { name: '刷新状态' }).click();
  await page.getByRole('button', { name: '查看查询结果' }).click();
  await expect(page.getByRole('dialog')).toContainText('测试证券');
  await expect(page.getByRole('button', { name: '下一页' })).toBeDisabled();
  await page.screenshot({ path: 'artifacts/screenshots/query-result.png' });
  tasks[0].updated -= 301;
  await page.getByRole('button', { name: '关闭', exact: true }).click();
  await page.getByRole('button', { name: '刷新状态' }).click();
  await expect(page.getByText('结果已过期，请重新查询')).toBeVisible();
  await page.getByRole('navigation', { name: '主要导航' }).getByRole('button', { name: '部署', exact: true }).click();
  await page.getByRole('button', { name: /家庭备用主机/ }).click();
  await expect(page.getByRole('button', { name: '启动服务', exact: true })).toBeDisabled();
  expect(errors).toEqual([]);
});

test('editor drafts survive refresh and secrets clear on close and logout', async ({ page }) => {
  const { sent, errors } = await app(page);
  await page.getByRole('button', { name: /办公室交易主机/ }).click();
  await page.getByRole('button', { name: '部署设置', exact: true }).click();
  await page.getByRole('textbox', { name: '备注', exact: true }).fill('尚未保存的备注');
  await page.waitForTimeout(5200);
  await expect(page.getByRole('textbox', { name: '备注', exact: true })).toHaveValue('尚未保存的备注');
  await page.getByRole('button', { name: '保存部署设置' }).click();
  await expect(page.getByRole('dialog')).not.toBeVisible();
  expect(sent.find(item => item.body.note === '尚未保存的备注')?.body.revision).toBe(1);
  await page.getByRole('button', { name: '部署设置', exact: true }).click();
  await page.getByRole('button', { name: '查看项目密钥', exact: true }).click();
  await expect(page.getByLabel('项目 API Key')).toHaveAttribute('type', 'password');
  await page.getByRole('button', { name: '显示密钥' }).click();
  await expect(page.getByLabel('项目 API Key')).toHaveValue('cfqr_synthetic-project-key');
  await page.getByRole('button', { name: '完成', exact: true }).click();
  expect(await page.locator('body').textContent()).not.toContain('cfqr_synthetic');
  expect(await page.evaluate(() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage))).not.toContain('synthetic');
  await page.getByRole('navigation', { name: '主要导航' }).getByRole('button', { name: '我的', exact: true }).click();
  await page.getByRole('button', { name: '退出登录' }).click();
  await expect(page.getByRole('button', { name: '登录并连接' })).toBeVisible();
  await page.screenshot({ path: 'artifacts/screenshots/login.png' });
  expect(errors).toEqual([]);
});

test('expired session clears the protected screens', async ({ page }) => {
  await app(page);
  await page.route('**/api/remote/v1/instances', route => route.fulfill({ status: 401, json: { ok: false, error: 'Expired' } }));
  await page.getByRole('button', { name: '刷新状态' }).click();
  await expect(page.getByRole('button', { name: '登录并连接' })).toBeVisible();
  await expect(page.getByText('办公室交易主机', { exact: true })).toHaveCount(0);
});

test('closing a key request prevents a late response reopening the secret', async ({ page }) => {
  const { errors } = await app(page);
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/remote/v1/instances/*/key', async route => {
    await gate;
    await route.fulfill({ json: { ok: true, api_key: 'cfqr_delayed-synthetic-key' } });
  });
  await page.getByRole('button', { name: /办公室交易主机/ }).click();
  await page.getByRole('button', { name: '部署设置', exact: true }).click();
  const request = page.waitForRequest('**/api/remote/v1/instances/*/key');
  await page.getByRole('button', { name: '查看项目密钥', exact: true }).click();
  await request;
  await page.getByRole('button', { name: '关闭', exact: true }).click();
  const response = page.waitForResponse('**/api/remote/v1/instances/*/key');
  release(); await response;
  await expect(page.getByText('已保存', { exact: true })).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByLabel('项目 API Key')).toHaveCount(0);
  expect(errors).toEqual([]);
});
