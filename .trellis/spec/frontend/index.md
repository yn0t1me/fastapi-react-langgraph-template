# Frontend Development Guidelines

## Current Scope

The frontend is a Vite SPA using React, TypeScript strict mode, pnpm, and
Tailwind CSS. It owns cookie-authenticated presentation, active-conversation
selection, navigation and streaming state; the server remains source of truth
for messages, identity and persistence. It does not own provider/database
credentials, access/refresh token values, graph code, or server-owned thread IDs.

## Guidelines Index

| Guide | Description | Status |
|---|---|---|
| [Directory Structure](./directory-structure.md) | Feature-first module placement | Active |
| [Component Guidelines](./component-guidelines.md) | Typed accessible Tailwind components | Active |
| [Hook Guidelines](./hook-guidelines.md) | Streaming hook behavior and cancellation | Active |
| [State Management](./state-management.md) | Durable conversations and safe browser storage | Active |
| [Quality Guidelines](./quality-guidelines.md) | Checks and review expectations | Active |
| [Type Safety](./type-safety.md) | API/SSE types and runtime parsing | Active |

## Required Checks

```bash
cd frontend
pnpm format:check
pnpm lint
pnpm typecheck
pnpm run test --run
pnpm build
```

Use `pnpm run test --run`, not `pnpm test --run`, because the latter can be
interpreted as a pnpm CLI option.
