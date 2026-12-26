import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `npm run dev` needs the Python server running too (python app.py --no-browser).
export default defineConfig({
  plugins: [react()],
  build: { outDir: "../jobhunter/app/static", emptyOutDir: true },
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8765",
        changeOrigin: true,
        // The server only answers its own page, so pass this page's requests on as its own.
        configure: (proxy) => proxy.on("proxyReq", (req) => {
          if (req.getHeader("origin")) req.setHeader("origin", "http://127.0.0.1:8765");
        }),
      },
    },
  },
});
