import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    // Mismo alias `@/*` que tsconfig.json; vitest no lo lee por su cuenta.
    alias: { '@': import.meta.dirname },
  },
  test: {
    environment: 'node',
    include: ['lib/**/*.test.ts'],
  },
});
