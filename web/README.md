# Kryvanta web

React + TypeScript + Vite + Tailwind CSS v4 frontend. See the root
[README](../README.md) for setup; from the repo root use `make web`,
`make test-web`, `make lint-web` and `make typecheck-web`.

- Theme tokens (Gruvbox dark) live in `src/index.css` under `@theme`. Use the
  semantic tokens (`bg-surface`, `text-ink-muted`, `border-border`, `text-accent`,
  `text-danger`…) instead of raw colors.
- Data fetching: `useAsync(loader)` returns `loading | success | error` and a
  `reload()`; render with `LoadingState`, `ErrorState` and `EmptyState`.
- API calls go through `src/lib/api.ts`, which maps the backend error envelope
  to `ApiError`.
