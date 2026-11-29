# Desktop apps

A desktop app is Tauri with the web stack from [`web.md`](web.md) as its frontend. Two things change.

| Job | Default | Reason |
| --- | --- | --- |
| Shell | Tauri v2, Rust backend | Small binaries, native webview, and a Rust backend for the heavy work. |
| Frontend | vite + TanStack Router as a single-page app, no TanStack Start | Tauri serves static files. Start is server-first, and Rust commands replace its server functions. |
| Frontend-backend bindings | tauri-specta | Generates TypeScript types and typed wrappers for Tauri commands and events. The frontend never calls `invoke()` with a bare string. |

Everything else (Query, DB, Tailwind, base-ui, cva, biome, bun) stays as in `web.md`.

Mark each Rust command with `#[specta::specta]` and export the bindings in debug builds, so the TypeScript file updates on every dev run. The `just check` recipe runs `cargo clippy` and `cargo test` next to the frontend checks.
