import { Capacitor, CapacitorHttp, registerPlugin } from '@capacitor/core';

interface SessionVault { read(): Promise<{ value?: string }>; save(options: { value: string }): Promise<void>; clear(): Promise<void> }
const vault = registerPlugin<SessionVault>('SessionVault');
export const native = Capacitor.isNativePlatform();
export const SITE = 'https://cfquant.org';
// Browser previews keep authentication in memory. Android persists only encrypted session data.
export const sessionStorage = {
  read: async () => native ? (await vault.read()).value || '' : '',
  save: async (value: string) => { if (native) await vault.save({ value }); },
  clear: async () => { if (native) await vault.clear(); },
};
export class ApiError extends Error {
  constructor(message: string, public status = 0, public code = '') { super(message); }
}
export interface Reply { status: number; data: Record<string, any> }
export type Transport = (path: string, method: string, token: string, body?: unknown) => Promise<Reply>;
export const transport: Transport = async (path, method, token, body) => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) };
  try {
    if (native) {
      const response = await CapacitorHttp.request({ url: SITE + path, method, headers, data: body,
        connectTimeout: 10000, readTimeout: 15000, disableRedirects: true, responseType: 'json' });
      return { status: response.status, data: typeof response.data === 'object' && response.data !== null ? response.data : {} };
    }
    const response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body),
      credentials: 'omit', cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(15000) });
    return { status: response.status, data: await response.json() };
  } catch { throw new ApiError('网络连接中断或请求超时，请检查网络后重试'); }
};
export class Api {
  token = '';
  constructor(private send: Transport = transport) {}
  async request<T>(path: string, body?: unknown, method = body === undefined ? 'GET' : 'POST'): Promise<T> {
    const response = await this.send(path, method, this.token, body);
    if (response.status < 200 || response.status >= 300 || !response.data.ok) {
      throw new ApiError(response.data.error || '服务暂时不可用，请稍后重试', response.status, response.data.code || '');
    }
    return response.data as T;
  }
}
