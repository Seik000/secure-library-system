# Secure Library System

A library management backend split into microservices, built as the final project for a secure distributed systems course. The interesting part is not the library domain, it is the security plumbing: every service sits behind a single gateway, nothing is exposed directly, and the gateway is where TLS and rate limiting live.

## Architecture

```
client
  |
  v
api-gateway (nginx, TLS + rate limit)
  |-- /api/auth/     -> auth-service     (FastAPI, port 8000)
  |-- /api/catalog/  -> catalog-service  (FastAPI)
  |-- /api/borrow/   -> borrow-service   (FastAPI)
  |-- /api/worker/   -> worker-service   (FastAPI)
                          |
                          +--> postgres (users, books, borrow_records)
                          +--> rabbitmq (borrow events, consumed by the worker)
```

- **api-gateway** - nginx with a self-signed TLS cert, an HTTP to HTTPS redirect, `limit_req` at 10 requests per minute with a burst of 5, security headers, and one `location` block per service.
- **auth-service** - registration and login, bcrypt password hashing, JWT issue and verify.
- **catalog-service** - book records and stock.
- **borrow-service** - borrow and return, validates the JWT before it touches the database, publishes an event to RabbitMQ.
- **worker-service** - consumes the borrow queue.
- **postgres** - schema in `db-init/init.sql`, mounted into the container's init directory.

## Running it

```bash
cp .env.example .env      # then fill in POSTGRES_*, JWT_SECRET
docker compose up --build
```

The gateway listens on 80 and 443. Service docs are proxied at `/api/auth/docs`, `/api/catalog/docs` and so on.

## Security decisions worth knowing about

- Services are on a private bridge network with no host ports; only the gateway is published.
- Passwords are bcrypt hashes, never stored or logged in clear.
- JWT verification happens in the service that needs the identity, not just at the edge, so a request that gets past the gateway still has to prove itself.
- Rate limiting is at the gateway because that is the only place that sees every request.

## Known weaknesses

- The services fall back to hardcoded credentials and a hardcoded JWT secret when the environment variables are missing (`super_secure_db_password_123`, `my_ultra_secure_jwt_signing_key_456`). That was convenient for grading and is wrong for anything else. Removing the fallbacks so a missing variable fails loudly is the first thing I would fix.
- The TLS certificate is self-signed, generated inside the gateway image.
- No tests, no CI, no token refresh, no role enforcement beyond a `role` column that exists but is not checked.
- The worker service has no retry or dead-letter handling on the queue.

## What I would do next

Strip the credential fallbacks, move the JWT secret to a mounted secret, add role checks on the borrow endpoints, and write integration tests that run against `docker compose` in CI.
