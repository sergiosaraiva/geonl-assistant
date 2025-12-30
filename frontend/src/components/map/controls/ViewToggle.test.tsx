/**
 * Tests for ViewToggle component
 */

import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import { ViewToggle, ViewToggleCompact } from "./ViewToggle";

const mockToggle3DView = jest.fn();
const mockSync2DTo3D = jest.fn();
const mockUseAppStore = jest.fn();

// Mock the app store
jest.mock("@/stores/appStore", () => ({
  useAppStore: () => mockUseAppStore(),
}));

// Mock detectWebGLCapabilities
jest.mock("@/types/visualization3d", () => ({
  detectWebGLCapabilities: jest.fn(() => ({
    supported: true,
    webgl2: true,
    maxTextureSize: 8192,
    vendor: "Mock Vendor",
    renderer: "Mock Renderer",
  })),
}));

describe("ViewToggle", () => {
  beforeEach(() => {
    jest.clearAllMocks();

    // Setup default mock implementation
    mockUseAppStore.mockReturnValue({
      is3DEnabled: false,
      toggle3DView: mockToggle3DView,
      sync2DTo3D: mockSync2DTo3D,
    });
  });

  describe("rendering", () => {
    it("should render the toggle button when WebGL is supported", () => {
      render(<ViewToggle />);

      const button = screen.getByRole("button");
      expect(button).toBeInTheDocument();
    });

    it("should not render when WebGL is not supported", async () => {
      const { detectWebGLCapabilities } = await import("@/types/visualization3d");
      (detectWebGLCapabilities as jest.Mock).mockReturnValueOnce({
        supported: false,
        webgl2: false,
        maxTextureSize: 0,
        vendor: "",
        renderer: "",
      });

      const { container } = render(<ViewToggle />);

      await waitFor(() => {
        expect(container.firstChild).toBeNull();
      });
    });

    it("should show 3D label when in 2D mode", () => {
      render(<ViewToggle />);

      expect(screen.getByText("3D")).toBeInTheDocument();
    });

    it("should show 2D label when in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggle />);

      expect(screen.getByText("2D")).toBeInTheDocument();
    });

    it("should render at default topright position", () => {
      const { container } = render(<ViewToggle />);

      const wrapper = container.firstChild as HTMLElement;
      expect(wrapper).toHaveClass("top-4", "right-4");
    });

    it("should render at custom position", () => {
      const { container } = render(<ViewToggle position="bottomleft" />);

      const wrapper = container.firstChild as HTMLElement;
      expect(wrapper).toHaveClass("bottom-4", "left-4");
    });

    it("should apply custom className", () => {
      const { container } = render(<ViewToggle className="custom-class" />);

      const wrapper = container.firstChild as HTMLElement;
      expect(wrapper).toHaveClass("custom-class");
    });
  });

  describe("interaction", () => {
    it("should toggle view when clicked in 2D mode", () => {
      render(<ViewToggle />);

      const button = screen.getByRole("button");
      fireEvent.click(button);

      expect(mockSync2DTo3D).toHaveBeenCalledTimes(1);
      expect(mockToggle3DView).toHaveBeenCalledTimes(1);
    });

    it("should toggle view when clicked in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggle />);

      const button = screen.getByRole("button");
      fireEvent.click(button);

      expect(mockSync2DTo3D).not.toHaveBeenCalled();
      expect(mockToggle3DView).toHaveBeenCalledTimes(1);
    });

    it("should not call handlers when WebGL is not supported", async () => {
      const { detectWebGLCapabilities } = await import("@/types/visualization3d");
      (detectWebGLCapabilities as jest.Mock).mockReturnValueOnce({
        supported: false,
        webgl2: false,
        maxTextureSize: 0,
        vendor: "",
        renderer: "",
      });

      const { container } = render(<ViewToggle />);

      await waitFor(() => {
        expect(container.firstChild).toBeNull();
      });

      expect(mockToggle3DView).not.toHaveBeenCalled();
      expect(mockSync2DTo3D).not.toHaveBeenCalled();
    });
  });

  describe("accessibility", () => {
    it("should have proper aria-label in 2D mode", () => {
      render(<ViewToggle />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("aria-label", "Switch to 3D view");
    });

    it("should have proper aria-label in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggle />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("aria-label", "Switch to 2D view");
    });

    it("should have proper aria-pressed state in 2D mode", () => {
      render(<ViewToggle />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("aria-pressed", "false");
    });

    it("should have proper aria-pressed state in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggle />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("aria-pressed", "true");
    });

    it("should have proper title attribute in 2D mode", () => {
      render(<ViewToggle />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("title", "Switch to 3D view");
    });

    it("should have proper title attribute in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggle />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("title", "Switch to 2D view");
    });
  });

  describe("visual states", () => {
    it("should show active indicator when in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggle />);

      // The active indicator is rendered as a span with specific classes
      const button = screen.getByRole("button");
      const indicator = button.querySelector(".bg-blue-500");
      expect(indicator).toBeInTheDocument();
    });

    it("should not show active indicator when in 2D mode", () => {
      render(<ViewToggle />);

      const button = screen.getByRole("button");
      const indicator = button.querySelector(".bg-blue-500");
      expect(indicator).not.toBeInTheDocument();
    });
  });
});

describe("ViewToggleCompact", () => {
  beforeEach(() => {
    jest.clearAllMocks();

    mockUseAppStore.mockReturnValue({
      is3DEnabled: false,
      toggle3DView: mockToggle3DView,
      sync2DTo3D: mockSync2DTo3D,
    });
  });

  describe("rendering", () => {
    it("should render compact button when WebGL is supported", () => {
      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      expect(button).toBeInTheDocument();
    });

    it("should not render when WebGL is not supported", async () => {
      const { detectWebGLCapabilities } = await import("@/types/visualization3d");
      (detectWebGLCapabilities as jest.Mock).mockReturnValueOnce({
        supported: false,
        webgl2: false,
        maxTextureSize: 0,
        vendor: "",
        renderer: "",
      });

      const { container } = render(<ViewToggleCompact />);

      await waitFor(() => {
        expect(container.firstChild).toBeNull();
      });
    });

    it("should show 3D text when in 2D mode", () => {
      render(<ViewToggleCompact />);

      expect(screen.getByText("3D")).toBeInTheDocument();
    });

    it("should show 2D text when in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggleCompact />);

      expect(screen.getByText("2D")).toBeInTheDocument();
    });

    it("should have compact size styling", () => {
      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      expect(button).toHaveClass("h-10", "w-10");
    });
  });

  describe("interaction", () => {
    it("should toggle view when clicked in 2D mode", () => {
      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      fireEvent.click(button);

      expect(mockSync2DTo3D).toHaveBeenCalledTimes(1);
      expect(mockToggle3DView).toHaveBeenCalledTimes(1);
    });

    it("should toggle view when clicked in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      fireEvent.click(button);

      expect(mockSync2DTo3D).not.toHaveBeenCalled();
      expect(mockToggle3DView).toHaveBeenCalledTimes(1);
    });
  });

  describe("accessibility", () => {
    it("should have proper aria-label in 2D mode", () => {
      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("aria-label", "Switch to 3D view");
    });

    it("should have proper aria-label in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("aria-label", "Switch to 2D view");
    });

    it("should have proper aria-pressed state", () => {
      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      expect(button).toHaveAttribute("aria-pressed", "false");
    });
  });

  describe("visual states", () => {
    it("should show ring styling when in 3D mode", () => {
      mockUseAppStore.mockReturnValueOnce({
        is3DEnabled: true,
        toggle3DView: mockToggle3DView,
        sync2DTo3D: mockSync2DTo3D,
      });

      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      expect(button).toHaveClass("ring-2", "ring-blue-500");
    });

    it("should not show ring styling when in 2D mode", () => {
      render(<ViewToggleCompact />);

      const button = screen.getByRole("button");
      expect(button).not.toHaveClass("ring-2");
    });
  });
});
