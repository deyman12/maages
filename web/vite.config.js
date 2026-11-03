import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  // Relative base: the same build works on GitHub Pages under /fbimages/
  // and when served by `python main.py --server` at the root.
  base: process.env.VITE_BASE || "./",
  plugins: [react(), tailwindcss()],
});
