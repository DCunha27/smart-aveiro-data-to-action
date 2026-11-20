import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// A API (FastAPI) corre em :8000 e serve a interface compilada em /app/.
// Em desenvolvimento (`npm run dev`) os pedidos à API são reencaminhados.
const API = ["/diagnosis", "/network", "/cases", "/pilot", "/scenarios", "/results", "/sheet"];

export default defineConfig({
  base: "/app/",
  plugins: [react()],
  server: { proxy: Object.fromEntries(API.map((p) => [p, "http://localhost:8000"])) },
  build: { chunkSizeWarningLimit: 2000 },
});
