export type Permission = 'queries' | 'service_control' | 'qmt_control';
export type Permissions = Record<Permission, boolean>;
export type Action = 'positions' | 'orders' | 'trades' | 'start_cfquant' | 'stop_cfquant' | 'restart_cfquant' | 'restart_qmt';
export type Operation = 'rotate' | 'revoke' | 'delete';
export interface Binding {
  id: string; name: string; account_masked?: string; account_type?: string; mode?: string;
  enabled?: boolean; qmt_state?: string; login_state?: string; login_message?: string;
  bridge_state?: string; revision: string; affected_bindings: string[];
}
export interface Instance {
  id: string; name: string; note: string; status: string; revision: number; last_seen: number;
  permissions: Permissions;
  key?: { can_reveal: boolean; prefix: string; id: string };
  snapshot: {
    version?: string; service_state?: string; permissions?: Permissions;
    capabilities?: Action[]; bindings?: Binding[];
  };
}
export interface Task {
  id: string; instance_id: string; action: Action; state: string; progress?: string; error_code?: string;
  created: number; updated: number; result_expired?: boolean;
  payload: { binding_id?: string; page?: number; page_size?: number; binding_revision?: string; affected_bindings?: string[] };
  result: { rows?: Record<string, unknown>[]; page?: number; has_more?: boolean; total?: number };
}
export interface Audit { action: string; outcome: string; created: number; task_id?: string }
export interface User { username: string; display_name?: string; is_shared?: boolean }
export interface TaskRequest { action: Action; payload: Task['payload']; idempotency_key: string; confirm?: string }
export const labels: Record<string, string> = {
  online: '代理在线', offline: '代理离线', pending: '等待接入', revoked: '已撤销',
  running: '运行中', stopped: '已停止', starting: '启动中', unavailable: '不可达', unknown: '未确认',
  ready: '已就绪', logged_in: '已登录', logging_in: '登录中', login_failed: '登录失败',
  client_login: '等待登录', waiting_button: '等待登录', disabled: '已禁用',
  queued: '等待执行', succeeded: '执行成功', failed: '执行失败', expired: '已过期',
  cancelled: '已取消', outcome_unknown: '结果待核对',
  positions: '持仓', orders: '委托', trades: '成交', start_cfquant: '启动服务',
  stop_cfquant: '停止服务', restart_cfquant: '重启服务', restart_qmt: '重启 QMT',
  create: '添加部署', edit: '修改部署', rotate: '轮换密钥', revoke: '撤销接入', delete: '删除部署', view_key: '查看密钥',
};
export const label = (value?: string) => labels[value || 'unknown'] || value;
export const isQuery = (action: Action) => ['positions', 'orders', 'trades'].includes(action);
export const activeTask = (task: Task) => ['queued', 'running'].includes(task.state);
export const emptyPermissions = (): Permissions => ({ queries: true, service_control: false, qmt_control: false });
export function operationReason(instance: Instance, action: Action, tasks: Task[], fresh: boolean, busy: boolean, binding?: Binding, now = Date.now()) {
  if (!fresh) return '状态尚未同步，请刷新后操作';
  if (instance.status !== 'online' || now / 1000 - instance.last_seen > 60) return '代理离线，请先恢复本地连接';
  if (busy || tasks.some(activeTask)) return '请等待当前任务完成';
  if (binding?.enabled === false) return '此账号绑定已禁用';
  const permission: Permission = isQuery(action) ? 'queries' : action === 'restart_qmt' ? 'qmt_control' : 'service_control';
  if (!instance.permissions?.[permission] || !instance.snapshot?.permissions?.[permission]) return '需同时开启官网与本地操作权限';
  if (!instance.snapshot?.capabilities?.includes(action)) return '本地服务当前不支持此操作';
  return '';
}
export function taskRequest(instance: Instance, action: Action, binding?: Binding, page = 1): TaskRequest {
  if ((isQuery(action) || action === 'restart_qmt') && !binding) throw new Error('请先选择绑定账号');
  const payload: Task['payload'] = binding ? { binding_id: binding.id } : {};
  if (isQuery(action)) Object.assign(payload, { page, page_size: 50 });
  if (action === 'restart_qmt') Object.assign(payload, { binding_revision: binding!.revision, affected_bindings: [...binding!.affected_bindings] });
  return { action, payload, idempotency_key: crypto.randomUUID(), ...(isQuery(action) ? {} : { confirm: instance.id }) };
}
export function resultAvailable(task: Task, now = Date.now()) {
  return task.state === 'succeeded' && !task.result_expired && now / 1000 - task.updated <= 300 && Array.isArray(task.result.rows);
}
