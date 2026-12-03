import path from 'node:path';
import fs from 'node:fs';
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

const root = __dirname;

export default defineConfig({
  plugins: [
    react(),
    {
      // Same rule as tsconfig: "@/x" means ./x, or ./src/x when ./x does not exist.
      name: 'at-alias',
      enforce: 'pre',
      async resolveId(source, importer) {
        if (!source.startsWith('@/')) return null;
        const rest = source.slice(2);
        const exists = (base: string) =>
          ['', '.ts', '.tsx', '/index.ts', '/index.tsx'].some((end) => fs.existsSync(base + end) && fs.statSync(base + end).isFile());
        const base = exists(path.join(root, rest)) ? path.join(root, rest) : path.join(root, 'src', rest);
        return this.resolve(base, importer, { skipSelf: true });
      },
    },
  ],
  test: {
    environment: 'jsdom',
    setupFiles: ['./unit-tests/setup.tsx'],
    include: ['unit-tests/**/*.test.{ts,tsx}'],
    testTimeout: 20000,
    coverage: {
      provider: 'v8',
      all: true,
      reportOnFailure: true,
      include: ['src/**/*.{ts,tsx}', 'lib/**/*.{ts,tsx}'],
      reporter: ['text', 'json-summary', 'json'],
    },
  },
});
