# Stage 7J: Reverse Proxy & HTTPS Design

## 1. Recommended Reverse Proxy: Caddy or Nginx (Design Only — No Live Domain)
- **HTTPS Termination:** Terminate TLS 1.2/1.3 at Caddy/Nginx; set `COOKIE_SECURE=true` in staging/production so `diya_session` is `Secure` + `HttpOnly`.
- **Routing:** Proxy `/` (redirects to `/dashboard/`), `/dashboard/*`, `/api/*`, `/health`, `/ready` -> `http://diya-backend:8012`.
- **Request Size & Timeouts:** `client_max_body_size 6m` (matching `MAX_UPLOAD_SIZE_BYTES=5MB` + multipart overhead); upstream read timeout `30s`.
- **Forwarded & Security Headers:** Forward `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Request-ID`; enforce `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
- **WebSockets / Rate Limiting:** Enable `Upgrade`/`Connection` headers if future voice streaming uses WebSockets; apply edge rate limiting on `/api/v1/auth/login`.
