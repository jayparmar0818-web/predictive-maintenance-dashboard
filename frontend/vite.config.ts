import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules")) {
            if (
              /recharts|d3-|victory|lodash|decimal.js|react-smooth|react-transition-group|react-lifecycles/.test(
                id,
              )
            )
              return "charts";
            if (/react-dom|react\/|react\\|scheduler/.test(id))
              return "react-vendor";
            return "vendor";
          }
        },
      },
    },
  },
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
