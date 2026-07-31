# Authentication system

## Goal

Replace the development-only browser local owner UUID with a real authenticated
user identity so registrations, logins and future user-scoped data have a
clear, secure server boundary.

## Confirmed Facts

- The implementation branch is `feature/authentication`, created from `dev`.
- The application is a host-run FastAPI + Vite SPA with Docker-managed
  PostgreSQL. Application schema changes use explicit Alembic migrations.
- Conversations currently use an opaque browser-generated UUID in
  `X-Local-Owner-Id`; it is explicitly documented as development isolation,
  not authentication. `conversations.owner_id` is `String(128)` and every
  repository operation is owner-scoped.
- The browser currently stores only that local owner UUID and its active
  conversation UUID. Provider/database credentials never enter browser code.
- Existing users have no accounts; existing local-owner conversations may be
  present in developer databases. They are deliberately not preserved or
  claimed during the authentication migration.

## Requirements

- Provide local email-and-password account registration, login and logout as
  the MVP identity boundary.
- Authenticate browser requests with a backend-issued short-lived access token
  in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie. Browser code must use
  `credentials: "include"` and must not read/store the token in localStorage.
- Do not migrate or claim existing development-only local-owner conversations.
  Authentication migration targets a clean local database: developers must
  explicitly export needed data or reset it before applying the new schema.
  Authenticated conversations must reference a real user with a database
  foreign key.
- Normalize email by trimming and lowercasing before storage; require its
  normalized value to be unique and no longer than 254 characters. Passwords
  must be 12--128 characters and are hashed with Argon2id plus a random salt;
  neither plaintext passwords nor password hashes are logged or returned.
- Registration duplicate and login credential failures use deliberately generic
  client-safe messages so login cannot reveal whether an account exists.
- Issue a short-lived access token plus a long-lived refresh token. Refresh
  sessions are persisted server-side, rotate on every refresh, and can be
  revoked so the product supports long-lived login and device management.
- Provide authenticated device management: list valid sessions with safe
  user-agent description, creation/last-used/expiry timestamps and current
  marker; revoke one non-current session; revoke all other sessions; and log
  out the current session by revoking it and clearing both cookies. Do not
  expose IP address or precise location in the MVP.
- Revoking a refresh session prevents future renewal. A previously issued
  short-lived access token remains usable only until it naturally expires;
  ordinary protected requests must not query refresh-session state.
- Use a 15-minute access token and a refresh session with a 14-day idle limit
  and a 30-day absolute lifetime. Each successful refresh rotates to a new
  token/session while preserving a `family_id`; the absolute expiry never moves
  past the original family limit.
- A replay attempt with a rotated or revoked refresh token revokes its entire
  token family and clears authentication cookies. Frontend refresh logic must
  coordinate concurrent `401` responses through one in-flight refresh request
  before retrying protected bootstrap calls.
- Make cookie security explicit in configuration. Local HTTP development uses
  `TEMPLATE_AUTH_COOKIE_SECURE=false`; production must explicitly set it true
  and fail safely on an insecure production configuration. Both cookies remain
  `HttpOnly` and `SameSite=Lax`; access and refresh cookies have distinct names
  and the refresh cookie is scoped only to the refresh endpoint. Frontend calls
  remain relative `/api` requests through the Vite proxy.
- Use a double-submit CSRF token plus Origin validation. The non-HttpOnly CSRF
  cookie contains only a random anti-CSRF value, never identity credentials;
  authenticated unsafe requests must supply its value in `X-CSRF-Token` and
  server comparison is constant-time. Registration, login and refresh also
  require a trusted same-origin/Vite-proxy Origin check.
- Provide a single application-level authentication experience: unauthenticated
  users see switchable login/registration forms; successful registration logs
  in automatically; auth restoration has a loading state; authenticated users
  see email, Account and logout in chat navigation; Account presents device
  management without adding a route library. Refresh failure/revocation returns
  the user to login with a safe session-ended message.
- Replace the local owner header as the source of conversation authorization
  while preserving server-side owner-scoped repository/API boundaries.
- Keep provider and database credentials server-only, preserve safe error
  envelopes, and avoid automatic schema mutation at application startup.
- Define password handling, session/token lifecycle, frontend restore/protected
  UI behavior, testing strategy, migration behavior, and operational settings
  before implementation.

## Out Of Scope

- Third-party OAuth, email delivery/verification, password reset, MFA, account
  recovery, organization/role management, production deployment and rate-limit
  infrastructure.

## Acceptance Criteria

- [ ] A visitor can register using a valid, previously unused normalized email
  and a 12--128 character password; successful registration authenticates that
  browser without exposing any token to JavaScript.
- [ ] Login accepts valid credentials and rejects nonexistent-account and
  wrong-password attempts with the same client-safe error. Password values and
  hashes never appear in API responses or logs.
- [ ] Authenticated conversation CRUD, chat streaming, Resume and permanent
  deletion use only the verified authenticated user; the browser sends neither
  `X-Local-Owner-Id` nor an arbitrary owner/thread identifier.
- [ ] Unauthenticated protected requests return a safe `401`; expired access
  can refresh once through a rotating refresh cookie, while unrecoverable
  refresh failure returns the SPA to the login view.
- [ ] Refresh rotation rejects/revokes replayed or revoked refresh tokens by
  revoking their family; session revocation prevents future refresh after at
  most the remaining 15-minute access-token lifetime.
- [ ] Account UI lists only the current user's safe device sessions, supports
  revoking another session and all other sessions, and supports current logout.
- [ ] Browser auth cookies follow configured secure/path/same-site attributes;
  unsafe authenticated requests require valid CSRF token and auth entry/refresh
  endpoints reject an untrusted Origin.
- [ ] An explicit clean-database reset is documented before this breaking
  anonymous-owner migration. FastAPI never auto-runs migrations or checkpoint
  setup.
- [ ] Backend/frontend unit/API/component tests and PostgreSQL integration tests
  cover the contracts above and all project quality commands pass.

## Open Decisions

- None. Token signing secret, trusted origin configuration and exact endpoint
  names are implementation details that will be specified in the design.
