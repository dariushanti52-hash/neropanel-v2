# NeroPanel V2Ray

GitHub-deployable self-hosted Xray/V2Ray management panel.

## Features
- Dark modern dashboard
- VLESS client management
- Enable/disable users
- Traffic-limit and expiry fields
- QR generation
- Subscription endpoint
- Xray REALITY config generation and validation
- SQLite persistence
- Dockerfile + Docker Compose
- Railway/Render deployment descriptors
- GitHub Actions Docker build

## Run
```bash
cp .env.example .env
docker compose up -d --build
```
Then open `http://SERVER:8080`.

**Important:** a serverless-only platform cannot run Xray. Use a container-capable VM/service with persistent storage and the required network permissions.
