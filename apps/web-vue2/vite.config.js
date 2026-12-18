import tailwindcss from "@tailwindcss/vite";
import vue2 from "@vitejs/plugin-vue2";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

// File-change events do not fire reliably inside OneDrive-synced folders on Windows,
// so poll for changes there (or anywhere when VITE_USE_POLLING=1).
const projectDir = fileURLToPath(new URL(".", import.meta.url));
const usePolling = process.env.VITE_USE_POLLING === "1" || /onedrive/i.test(projectDir);

export default defineConfig({
  plugins: [vue2(), tailwindcss()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    port: 3000,
    host: "127.0.0.1",
    watch: usePolling ? { usePolling: true, interval: 300 } : undefined,
  },
});
