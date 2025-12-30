/**
 * Tests for BufferControl component.
 */
import { render, screen, fireEvent } from "@testing-library/react";
import { BufferControl } from "../BufferControl";
import { useMapInteractionStore } from "@/stores/mapInteractionStore";

describe("BufferControl", () => {
  beforeEach(() => {
    useMapInteractionStore.getState().clearAll();
  });

  describe("visibility", () => {
    it("should not render when no features are selected", () => {
      const { container } = render(<BufferControl />);
      expect(container.firstChild).toBeNull();
    });

    it("should render when features are selected", () => {
      const store = useMapInteractionStore.getState();
      store.selectFeature({
        layerName: "geo_parks",
        featureId: 1,
        geometry: null,
        properties: null,
      });

      render(<BufferControl />);
      expect(screen.getByText("Buffer Distance")).toBeInTheDocument();
    });
  });

  describe("preset buttons", () => {
    beforeEach(() => {
      const store = useMapInteractionStore.getState();
      store.selectFeature({
        layerName: "geo_parks",
        featureId: 1,
        geometry: null,
        properties: null,
      });
    });

    it("should render all preset buttons", () => {
      render(<BufferControl />);

      expect(screen.getByText("100m")).toBeInTheDocument();
      expect(screen.getByText("500m")).toBeInTheDocument();
      expect(screen.getByText("1km")).toBeInTheDocument();
      expect(screen.getByText("5km")).toBeInTheDocument();
    });

    it("should set buffer to 100m when clicking 100m button", () => {
      render(<BufferControl />);

      fireEvent.click(screen.getByText("100m"));

      expect(useMapInteractionStore.getState().bufferMeters).toBe(100);
    });

    it("should set buffer to 500m when clicking 500m button", () => {
      render(<BufferControl />);

      fireEvent.click(screen.getByText("500m"));

      expect(useMapInteractionStore.getState().bufferMeters).toBe(500);
    });

    it("should set buffer to 1000m when clicking 1km button", () => {
      render(<BufferControl />);

      fireEvent.click(screen.getByText("1km"));

      expect(useMapInteractionStore.getState().bufferMeters).toBe(1000);
    });

    it("should set buffer to 5000m when clicking 5km button", () => {
      render(<BufferControl />);

      fireEvent.click(screen.getByText("5km"));

      expect(useMapInteractionStore.getState().bufferMeters).toBe(5000);
    });

    it("should toggle off when clicking same preset twice", () => {
      render(<BufferControl />);

      // Use 1km preset which won't collide with slider value display (shows as km)
      fireEvent.click(screen.getByText("1km"));
      expect(useMapInteractionStore.getState().bufferMeters).toBe(1000);

      fireEvent.click(screen.getByText("1km"));
      expect(useMapInteractionStore.getState().bufferMeters).toBeNull();
    });
  });

  describe("slider", () => {
    beforeEach(() => {
      const store = useMapInteractionStore.getState();
      store.selectFeature({
        layerName: "geo_parks",
        featureId: 1,
        geometry: null,
        properties: null,
      });
    });

    it("should render slider", () => {
      render(<BufferControl />);

      const slider = screen.getByRole("slider");
      expect(slider).toBeInTheDocument();
    });

    it("should update buffer when slider changes", () => {
      render(<BufferControl />);

      const slider = screen.getByRole("slider");
      fireEvent.change(slider, { target: { value: "2500" } });

      expect(useMapInteractionStore.getState().bufferMeters).toBe(2500);
    });

    it("should set buffer to null when slider is 0", () => {
      render(<BufferControl />);

      const slider = screen.getByRole("slider");
      fireEvent.change(slider, { target: { value: "0" } });

      expect(useMapInteractionStore.getState().bufferMeters).toBeNull();
    });

    it("should display formatted distance", () => {
      render(<BufferControl />);

      const slider = screen.getByRole("slider");
      fireEvent.change(slider, { target: { value: "2500" } });

      expect(screen.getByText("2.5km")).toBeInTheDocument();
    });

    it("should display meters for values under 1km", () => {
      render(<BufferControl />);

      const slider = screen.getByRole("slider");
      fireEvent.change(slider, { target: { value: "750" } });

      // Use 750m instead of 500m to avoid collision with preset button
      expect(screen.getByText("750m")).toBeInTheDocument();
    });
  });

  describe("positioning", () => {
    beforeEach(() => {
      const store = useMapInteractionStore.getState();
      store.selectFeature({
        layerName: "geo_parks",
        featureId: 1,
        geometry: null,
        properties: null,
      });
    });

    it("should render in bottom center by default", () => {
      const { container } = render(<BufferControl />);
      const div = container.firstChild as HTMLElement;

      expect(div.className).toContain("bottom-4");
      expect(div.className).toContain("-translate-x-1/2");
    });

    it("should render in bottom left when specified", () => {
      const { container } = render(<BufferControl position="bottomleft" />);
      const div = container.firstChild as HTMLElement;

      expect(div.className).toContain("bottom-4");
      expect(div.className).toContain("left-4");
    });

    it("should render in bottom right when specified", () => {
      const { container } = render(<BufferControl position="bottomright" />);
      const div = container.firstChild as HTMLElement;

      expect(div.className).toContain("bottom-4");
      expect(div.className).toContain("right-4");
    });
  });
});
