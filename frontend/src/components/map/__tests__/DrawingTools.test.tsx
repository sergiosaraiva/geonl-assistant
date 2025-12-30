/**
 * Tests for DrawingTools component.
 */

import { render, screen, fireEvent } from "@testing-library/react";
import { DrawingTools } from "../DrawingTools";
import { useMapInteractionStore } from "@/stores/mapInteractionStore";

// Mock the lucide-react icons
jest.mock("lucide-react", () => ({
  Pentagon: () => <span data-testid="pentagon-icon" />,
  Circle: () => <span data-testid="circle-icon" />,
  Square: () => <span data-testid="square-icon" />,
  MousePointer: () => <span data-testid="pointer-icon" />,
  Hand: () => <span data-testid="hand-icon" />,
  Trash2: () => <span data-testid="trash-icon" />,
}));

describe("DrawingTools", () => {
  // Reset store before each test
  beforeEach(() => {
    const store = useMapInteractionStore.getState();
    store.clearAll();
  });

  describe("rendering", () => {
    it("should render all tool buttons", () => {
      render(<DrawingTools />);

      // Check for all tools
      expect(screen.getByTitle("Pan")).toBeInTheDocument();
      expect(screen.getByTitle("Select")).toBeInTheDocument();
      expect(screen.getByTitle("Draw Polygon")).toBeInTheDocument();
      expect(screen.getByTitle("Draw Circle")).toBeInTheDocument();
      expect(screen.getByTitle("Draw Rectangle")).toBeInTheDocument();
    });

    it("should not show clear button when no context exists", () => {
      render(<DrawingTools />);

      expect(screen.queryByTitle("Clear Selection")).not.toBeInTheDocument();
    });

    it("should show clear button when spatial context exists", () => {
      // Add drawn geometry to create context
      const store = useMapInteractionStore.getState();
      store.completeDrawing({
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]],
      });

      render(<DrawingTools />);

      expect(screen.getByTitle("Clear Selection")).toBeInTheDocument();
    });

    it("should render in topleft position by default", () => {
      const { container } = render(<DrawingTools />);
      const toolsDiv = container.firstChild as HTMLElement;

      expect(toolsDiv.className).toContain("left-2");
      expect(toolsDiv.className).toContain("top-16");
    });

    it("should render in topright position when specified", () => {
      const { container } = render(<DrawingTools position="topright" />);
      const toolsDiv = container.firstChild as HTMLElement;

      expect(toolsDiv.className).toContain("right-2");
      expect(toolsDiv.className).toContain("top-16");
    });
  });

  describe("interactions", () => {
    it("should activate pan mode when Pan button is clicked", () => {
      render(<DrawingTools />);

      fireEvent.click(screen.getByTitle("Pan"));

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("pan");
    });

    it("should activate select mode when Select button is clicked", () => {
      render(<DrawingTools />);

      fireEvent.click(screen.getByTitle("Select"));

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("select");
    });

    it("should start polygon drawing when Polygon button is clicked", () => {
      render(<DrawingTools />);

      fireEvent.click(screen.getByTitle("Draw Polygon"));

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("draw");
      expect(state.drawingMode).toBe("polygon");
      expect(state.isDrawing).toBe(true);
    });

    it("should start circle drawing when Circle button is clicked", () => {
      render(<DrawingTools />);

      fireEvent.click(screen.getByTitle("Draw Circle"));

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("draw");
      expect(state.drawingMode).toBe("circle");
      expect(state.isDrawing).toBe(true);
    });

    it("should start rectangle drawing when Rectangle button is clicked", () => {
      render(<DrawingTools />);

      fireEvent.click(screen.getByTitle("Draw Rectangle"));

      const state = useMapInteractionStore.getState();
      expect(state.interactionMode).toBe("draw");
      expect(state.drawingMode).toBe("rectangle");
      expect(state.isDrawing).toBe(true);
    });

    it("should clear all when Clear button is clicked", () => {
      // Add context first
      const store = useMapInteractionStore.getState();
      store.completeDrawing({
        type: "Polygon",
        coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]],
      });
      store.selectFeature({
        layerName: "geo_parks",
        featureId: 1,
        geometry: null,
        properties: null,
      });
      store.setBufferMeters(500);

      render(<DrawingTools />);

      fireEvent.click(screen.getByTitle("Clear Selection"));

      const state = useMapInteractionStore.getState();
      expect(state.drawnGeometry).toBeNull();
      expect(state.selectedFeatures).toEqual([]);
      expect(state.bufferMeters).toBeNull();
    });
  });

  describe("active state", () => {
    it("should highlight Pan button when in pan mode", () => {
      const store = useMapInteractionStore.getState();
      store.setInteractionMode("pan");

      render(<DrawingTools />);

      const panButton = screen.getByTitle("Pan");
      // The active button should have "default" variant styling
      expect(panButton.className).not.toContain("ghost");
    });

    it("should highlight Select button when in select mode", () => {
      const store = useMapInteractionStore.getState();
      store.setInteractionMode("select");

      render(<DrawingTools />);

      const selectButton = screen.getByTitle("Select");
      expect(selectButton.className).not.toContain("ghost");
    });

    it("should highlight Polygon button when drawing polygon", () => {
      const store = useMapInteractionStore.getState();
      store.startDrawing("polygon");

      render(<DrawingTools />);

      const polygonButton = screen.getByTitle("Draw Polygon");
      expect(polygonButton.className).not.toContain("ghost");
    });

    it("should highlight Circle button when drawing circle", () => {
      const store = useMapInteractionStore.getState();
      store.startDrawing("circle");

      render(<DrawingTools />);

      const circleButton = screen.getByTitle("Draw Circle");
      expect(circleButton.className).not.toContain("ghost");
    });
  });
});
