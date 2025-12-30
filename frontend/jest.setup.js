import "@testing-library/jest-dom";

// Mock window.matchMedia for components that use media queries
Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: jest.fn().mockImplementation((query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: jest.fn(),
    removeListener: jest.fn(),
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
    dispatchEvent: jest.fn(),
  })),
});

// Mock IntersectionObserver
class MockIntersectionObserver {
  constructor() {}
  observe() {}
  unobserve() {}
  disconnect() {}
}
window.IntersectionObserver = MockIntersectionObserver;

// Mock ResizeObserver
class MockResizeObserver {
  constructor() {}
  observe() {}
  unobserve() {}
  disconnect() {}
}
window.ResizeObserver = MockResizeObserver;

// Suppress console errors during tests (optional)
const originalError = console.error;
beforeAll(() => {
  console.error = (...args) => {
    if (
      typeof args[0] === "string" &&
      args[0].includes("Warning: ReactDOM.render is no longer supported")
    ) {
      return;
    }
    originalError.call(console, ...args);
  };
});

afterAll(() => {
  console.error = originalError;
});

// Mock WebGL context for 3D visualization tests
class MockWebGLRenderingContext {
  getParameter(param) {
    if (param === 3379) return 8192; // MAX_TEXTURE_SIZE
    return null;
  }
  getExtension() {
    return null;
  }
}

class MockWebGL2RenderingContext extends MockWebGLRenderingContext {}

global.WebGLRenderingContext = MockWebGLRenderingContext;
global.WebGL2RenderingContext = MockWebGL2RenderingContext;

// Mock HTMLCanvasElement.getContext for WebGL
HTMLCanvasElement.prototype.getContext = jest.fn((contextType) => {
  if (contextType === "webgl" || contextType === "webgl2") {
    return new MockWebGLRenderingContext();
  }
  return null;
});

// Mock deck.gl modules
jest.mock("@deck.gl/react", () => ({
  __esModule: true,
  default: jest.fn(({ children }) => children),
}));

jest.mock("@deck.gl/layers", () => ({
  GeoJsonLayer: jest.fn(),
}));

jest.mock("@deck.gl/core", () => ({
  MapView: jest.fn(),
}));

// Mock maplibre-gl
jest.mock("maplibre-gl", () => ({
  __esModule: true,
  default: {},
}));

// Mock react-map-gl
jest.mock("react-map-gl", () => ({
  Map: jest.fn(() => null),
}));

// Mock crypto.randomUUID for tests
if (typeof crypto === "undefined" || !crypto.randomUUID) {
  Object.defineProperty(global, "crypto", {
    value: {
      randomUUID: () => "test-uuid-" + Math.random().toString(36).substring(7),
    },
  });
}
