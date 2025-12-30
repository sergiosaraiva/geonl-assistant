/**
 * Jest configuration for GeoNL Assistant frontend tests
 */
const nextJest = require("next/jest");

const createJestConfig = nextJest({
  // Provide the path to your Next.js app
  dir: "./",
});

/** @type {import('jest').Config} */
const customJestConfig = {
  setupFilesAfterEnv: ["<rootDir>/jest.setup.js"],
  testEnvironment: "jsdom",
  moduleNameMapper: {
    "^@/(.*)$": "<rootDir>/src/$1",
  },
  testPathIgnorePatterns: ["<rootDir>/node_modules/", "<rootDir>/.next/", "<rootDir>/e2e/"],
  collectCoverageFrom: [
    "src/components/map/**/*.{ts,tsx}",
    "!src/components/map/**/*.d.ts",
  ],
  coverageThreshold: {
    // Focus on utility functions which are easier to unit test
    "src/components/map/utils/**": {
      branches: 80,
      functions: 90,
      lines: 90,
      statements: 90,
    },
  },
};

module.exports = createJestConfig(customJestConfig);
