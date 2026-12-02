/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Chỉ cần biến môi trường — không kéo cả @types/node vào chỉ vì một dòng.
declare const process: { env: Record<string, string | undefined> };

// Khi phát triển: /api chuyển sang backend (mặc định bản Docker ở cổng 18090, hoặc uvicorn chạy tay).
// Bản build là tệp tĩnh; Caddy phục vụ nó và chuyển /api sang dịch vụ api (deploy/Caddyfile).
const API = process.env.SANG_LOC_API ?? "http://127.0.0.1:18090";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": { target: API, changeOrigin: true } } },
  preview: { port: 4173, proxy: { "/api": { target: API, changeOrigin: true } } },
  build: { outDir: "dist", sourcemap: false },
  // Phép thử chỉ kiểm hàm thuần và lớp gọi API (fetch có sẵn trong Node) — không cần DOM giả.
  test: { environment: "node", globals: false },
});
