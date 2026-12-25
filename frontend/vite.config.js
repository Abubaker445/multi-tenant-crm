import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The browser only talks to Vite, which forwards /api to Django. No CORS setup is needed.
const proxy = {
  "/api": { target: process.env.API_URL || "http://127.0.0.1:8000", changeOrigin: true },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 5173, proxy },
});
