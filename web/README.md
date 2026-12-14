Frontend workspace for TechIntel (Next.js App Router).
See the root [README.md](../README.md) for setup, development commands, and checks.

## Design system

This app uses the `workspace` design system installed under `src/design-system/` (locale `en`, patterns `app-shell` and `record`).

- **Do not edit files in `src/design-system/`** directly (DS-CORE-06).
- To reinstall or update from the design system repository:
  ```bash
  node <design-system-repo>/scripts/install-ds.mjs workspace web --locale en --patterns app-shell,record
  ```
- Run `npm run check-ds` to verify design system token usage and contract rules.

## End-to-end tests

Playwright tests live in `e2e/` and run against a production build backed by the local mock API in `e2e/mock-api.ts`:

```bash
npm run test:e2e
```

Full-page screenshots for desktop (`1440x900`) and mobile (`390x844`) are written to `e2e/screenshots/` (gitignored).
