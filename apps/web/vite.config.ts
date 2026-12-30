import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');

  return {
    plugins: [react(), tailwindcss()],
    build: {
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              {
                name: 'three-core',
                test: /[\\/]node_modules[\\/]three[\\/]/,
                maxSize: 450_000,
              },
              {
                name: 'three-stdlib',
                test: /[\\/]node_modules[\\/]three-stdlib[\\/]/,
                maxSize: 450_000,
              },
              {
                name: 'react-three',
                test: /[\\/]node_modules[\\/]@react-three[\\/]/,
              },
            ],
          },
        },
      },
    },
    server: {
      host: '127.0.0.1',
      proxy: {
        '/api': {
          target: env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
  };
});
