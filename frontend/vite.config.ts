import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

const frontendDir = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig(({ mode }) => {
  // Backend mà dev server chuyển tiếp /api tới. Mặc định gateway chạy local;
  // đặt API_PROXY_TARGET trong frontend/.env.local (đã gitignore) để dùng backend khác,
  // ví dụ API_PROXY_TARGET=https://api.hirelens.dpdns.org
  const env = { ...loadEnv(mode, "..", ""), ...loadEnv(mode, frontendDir, "") };
  const apiTarget = env.API_PROXY_TARGET?.trim() || "http://localhost:8080";

  return {
    plugins: [react()],
    // Dùng chung file .env ở gốc repo (chỉ biến có tiền tố VITE_ được đưa ra trình duyệt)
    envDir: "..",
    server: {
      port: 5173,
      proxy: {
        "/api": {
          target: apiTarget,
          changeOrigin: true,
        },
      },
    },
  };
});
