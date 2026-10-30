// HARMOS Q-DECK PM2 Ecosystem Config — PRODUCTION
// Two apps: backend gateway (:8002) + frontend Q-DECK (:3000)
// Isolated from your other PM2 projects — each PM2 app is namespaced.
// Usage: cd "C:\Harmos AI" && pm2 delete all && pm2 start ecosystem.config.js
// Production: gateway serves the API; vite preview serves the built dist/
// USPTO Patent #63/915,788
module.exports = {
  apps: [
    {
      name: "harmos-gateway",
      script: "run_gateway.py",
      cwd: "C:/Harmos AI",
      interpreter: "C:/Program Files/Python312/python.exe",
      autorestart: true,
      watch: false,
      max_memory_restart: "500M",
      env: {
        HARMOS_PORT: "8002",
        HARMOS_HOST: "127.0.0.1",
        PYTHONPATH: "C:/Harmos AI"
      }
    },
    {
      name: "harmos-qdeck",
      script: "node_modules/vite/bin/vite.js",
      args: "--port 3000",
      cwd: "C:/Harmos AI/harmos-frontend-v2",
      autorestart: true,
      watch: false,
      max_memory_restart: "300M"
    }
  ]
};