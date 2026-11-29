# Web and TypeScript

| Job | Default | Reason |
| --- | --- | --- |
| Runtime and package manager | bun | One binary installs, runs `.ts` directly, and tests. |
| Full-stack framework | TanStack Start | Type-safe routing and server functions from the same family as Router and Query. |
| Routing | TanStack Router | Routes, params, and search params are fully typed. |
| Data fetching and client state | TanStack Query, TanStack DB for synced collections | Cache, refetch, and live queries without a separate state library. |
| Tables | TanStack Table | Headless, so it takes the app's own styling. |
| Build and dev server | vite | Start and Router build on it, and it is fast. |
| Styling | Tailwind CSS v4 via `@tailwindcss/vite` | No config file, and styles sit next to the markup. |
| UI primitives | base-ui (`@base-ui/react`) with class-variance-authority | Accessible unstyled parts. cva gives typed variants over Tailwind classes. |
| Lint and format | biome | One tool and one config for both jobs. |
| Tests | `bun test` | Built into the runtime, so nothing extra to install. |

A TypeScript tool or library with no UI uses the same runtime, lint, and test rows.

If a template ships eslint and prettier (the TanStack Start template does), keep the template's setup for that project. It counts as an existing project choice.
