/** @type {import('next').NextConfig} */
const nextConfig = {
  webpack: (config) => {
    // Alias mapbox-gl to maplibre-gl for react-map-gl compatibility
    config.resolve.alias = {
      ...config.resolve.alias,
      "mapbox-gl": "maplibre-gl",
    };
    return config;
  },
  // Transpile deck.gl modules for compatibility
  transpilePackages: [
    "@deck.gl/core",
    "@deck.gl/layers",
    "@deck.gl/geo-layers",
    "@deck.gl/react",
    "@deck.gl/mapbox",
  ],
};

module.exports = nextConfig;
