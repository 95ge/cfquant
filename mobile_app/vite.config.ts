import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    port: 5178, strictPort: true,
    // Browser development stays same-origin. The APK uses the native HTTP adapter.
    proxy: { '/api': {
      target: 'https://cfquant.org', changeOrigin: true,
      configure(proxy) {
        proxy.on('proxyReq', request => {
          request.removeHeader('origin'); request.removeHeader('sec-fetch-site');
        });
      },
    } },
  },
  build: { target: 'es2022', sourcemap: false },
});
