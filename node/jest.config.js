'use strict'

/** @type {import('jest').Config} */
module.exports = {
  testEnvironment: 'node',
  testMatch: ['**/tests/**/*.test.js'],
  // The native addon must be built before tests run.
  // CI: run `napi build --platform --release` first.
  globalSetup: undefined,
  verbose: true,
}
