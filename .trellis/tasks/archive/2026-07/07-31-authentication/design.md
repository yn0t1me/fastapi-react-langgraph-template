# Technical Design: Local Authentication and Rotating Sessions

## Architecture

```text
React SPA -> relative /api requests with credentials: include + CSRF header
     |                        |
     |                  Vite development proxy
     v                        v
FastAPI auth dependency -> current user UUID -> owner-scoped conversations
     |
     +-> users / refresh_sessions (SQLAlchemy + Alembic)
     +-> signed 15-minute access cookie + opaque rotating refresh cookie
```

The local browser UUID and `X-Local-Owner-Id` disappear. Authentication maps a
verified access-token `sub` claim to a user UUID; conversations reference that
user through a database foreign key. Existing local-owner development data is
not migrated or claimed. Developers explicitly reset/export it before applying
the migration.

## Persistence Model

### Users

`users` has UUID `id`, normalized unique `email`, Argon2id `password_hash`, and
creation/update timestamps. Email is trimmed/lowercased before validation and
storage. Password input is never persisted, returned or logged.

### Refresh Sessions

Each opaque random refresh token has a row with UUID `id`, user UUID foreign key,
stable UUID `family_id`, SHA-256 token digest, optional parent row UUID,
sanitized/truncated user-agent description, created/last-used timestamps,
idle/absolute expiry timestamps, rotation/revocation timestamps and reason.

The first login row starts a family. A refresh atomically marks the old row
rotated and inserts the successor with the same family and fixed original
absolute expiry. A token presented after rotation/revocation is a replay:
revoke every non-revoked row in that family, clear cookies and return a safe
unauthenticated response. Device management is family-scoped: the session list
groups current valid family records, and revocation targets the family rather
than a superseded token row.

## Cookies and Tokens

| Artifact | Format / lifetime | Cookie attributes |
| --- | --- | --- |
| Access token | HS256 JWT, `sub` user UUID + `sid` family UUID, 15 minutes | HttpOnly, SameSite=Lax, `Path=/api/v1` |
| Refresh token | 256-bit opaque random secret, 14-day idle / 30-day absolute | HttpOnly, SameSite=Lax, `Path=/api/v1/auth/refresh` |
| CSRF token | random non-identity value | readable, SameSite=Lax, `Path=/` |

`TEMPLATE_AUTH_COOKIE_SECURE=false` is an explicit development-only default for
local HTTP. In production, a false value is a startup configuration error. A
strong `TEMPLATE_AUTH_JWT_SECRET` is required for signing/verification. Trusted
Origins are an explicit configured allowlist, with local Vite origins in the
development example and deployment-specific values in production.

Access JWT verification remains stateless during ordinary protected requests;
the refresh-session table is not queried. This means a revoked device keeps any
already-issued access token until its 15-minute expiry, then cannot renew.

## HTTP Contracts

All routes remain under `/api/v1/auth`. Successful auth responses expose only a
safe user/session DTO; tokens are delivered only in cookies.

| Method / path | Auth / CSRF | Behavior |
| --- | --- | --- |
| `POST /auth/register` | trusted Origin | Validate account, generic duplicate failure, create user/family, set cookies |
| `POST /auth/login` | trusted Origin | Generic invalid-credential failure or create family/set cookies |
| `POST /auth/refresh` | trusted Origin + refresh cookie | Atomically rotate token or revoke replay family / clear cookies |
| `POST /auth/logout` | access + CSRF | Revoke current family and clear all auth cookies |
| `GET /auth/me` | access | Return current authenticated user |
| `GET /auth/sessions` | access | Return valid session families, current marker and safe metadata |
| `DELETE /auth/sessions/{family_id}` | access + CSRF | Revoke a non-current family; current target is rejected |
| `POST /auth/sessions/revoke-others` | access + CSRF | Revoke all other valid families |

Conversation routes use `Depends(get_current_user)` instead of the local owner
header. All unsafe authenticated routes require double-submit CSRF: a request
`X-CSRF-Token` must equal the readable CSRF cookie with constant-time compare.
Registration/login/refresh also require a configured trusted Origin. The same
safe error envelope remains in use; unknown/foreign conversations remain 404.

## Frontend Data Flow

An `auth` feature owns cookie-based API calls, readable CSRF-cookie handling,
the single-flight refresh promise and an `AuthProvider`/hook. Every fetch uses
relative `/api` with `credentials: 'include'`; unsafe calls add the CSRF header.
At bootstrap, `/auth/me` runs once; only an unauthenticated response attempts
the shared refresh then retries. On unrecoverable refresh failure, it clears
in-memory chat/auth state and enters the login view.

The existing chat feature keeps only active conversation ID in localStorage.
`localOwner.ts`, `X-Local-Owner-Id`, and local-owner state/tests are removed.
The App switches among auth loading, unauthenticated forms, chat and Account
views using component state. Account API/state renders session families and
supports revoke-one/revoke-others; logout returns to login.

## Security and Operations

- Use `argon2-cffi` for password hashing and `PyJWT` for signed access JWTs;
  refresh secrets are random opaque values and only SHA-256 digests reach the DB.
- Do not log Authorization/cookies, passwords, refresh values, JWTs, CSRF
  values, full user-agent strings or generic credential exceptions.
- No automatic Alembic/checkpointer setup is added. The documentation requires
  explicit local reset before migrating old anonymous databases.
- Cookie clearing must match set-cookie names/paths/secure policy exactly.
- No CORS relaxation is introduced; frontend uses the Vite `/api` proxy.

## Tests and Rollback

Database-free API/service tests use fake auth repositories, clocks and token
providers. PostgreSQL integration tests verify schema constraints and atomic
rotation/replay revocation. Frontend tests cover bootstrap, concurrent refresh,
forms, cookie/CSRF headers, auth-state reset and device controls. Existing chat
tests migrate to authenticated dependency fakes.

Rollback before use is a normal branch rollback. Once the Alembic migration is
applied, rollback requires an explicit clean local database reset per the agreed
non-migration boundary; no automatic conversion back to anonymous owner IDs is
provided.
