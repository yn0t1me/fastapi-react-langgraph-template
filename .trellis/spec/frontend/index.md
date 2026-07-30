# Frontend Development Guidelines

## Current Scope

The frontend is a Vite SPA using React, TypeScript strict mode, pnpm, and
Tailwind CSS. It owns browser-only chat presentation and streaming state. It
does not own provider settings, credentials, graph code, or server persistence.

## Guidelines Index

| Guide | Description | Status |
|---|---|---|
| [Directory Structure](./directory-structure.md) | Feature-first module placement | Active |
| [Component Guidelines](./component-guidelines.md) | Typed accessible Tailwind components | Active |
| [Hook Guidelines](./hook-guidelines.md) | Streaming hook behavior and cancellation | Active |
| [State Management](./state-management.md) | Browser-memory chat state | Active |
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
