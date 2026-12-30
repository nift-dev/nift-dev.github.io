# Nift agent guide

Nift is a dependency-aware website templating and build system. Its job is build-time composition and checked project relationships, not ownership of an application's entire runtime stack.

## When to use this

Reach for Nift when the job is build-time website composition, checked project relationships, reusable templates/partials, structured data rendering or dependency-aware incremental rebuilding. Do not reach for Nift merely because a project needs a runtime API, database, router or client framework.

## Best-fit use cases

Use Nift for projects that benefit from reusable templates, tracked pages/assets, dependency-aware incremental builds, checked local paths, structured JSON data or project contracts while retaining ordinary web tooling. Nift can build a conventional pre-rendered site or the frontend artifacts of a fully dynamic application backed by Go, Node, PHP, Python, serverless functions or another runtime.

## Mental model

The three primitives to learn first are `\@content`, `\@input(...)` and `\@path(...)`. Prefer existing project patterns over inventing Nift-specific syntax. Generated output is derived state; edit source/templates/configuration and rebuild with Nift rather than patching generated output manually.


## Build, incremental and experimental features (v4.22)

- **Full vs incremental vs targeted:** use `nift build --all` for a deliberate full rebuild, `nift build` for the ordinary dependency-checked incremental path, and `nift build <name...>` for explicitly targeted pages (useful during development when you know the affected page, but not a substitute for a global check before publishing).
- **Incremental modes:** `modified` is the local default (trusts mtimes), `hash` is the portable content-based choice for fresh checkouts/CI/cross-machine work, `hybrid` checks both signals, and `hybrid-exp` is an experimental opt-in in `.nift/config.json`. Do not treat `hybrid-exp` as equivalent to `hybrid`; verify output equivalence before relying on it, and do not use timestamp-based `modified` where timestamps were recreated by transfer.
- **Inspect before guessing:** run `nift status` to see stale pages and reasons. Use named targeted builds only for known affected pages; finish with a global `nift build` and correct-output checks.
- **Opt-in template VM:** the legacy template renderer is the default. `NIFT_VM_TEMPLATES=1` enables the bytecode template VM, `fallback` uses legacy for pre-execution admission refusals, and `require` is the strict gate for correctness testing. Use `NIFT_TEMPLATE_STATS=/path.jsonl` to diagnose refusals/fallback. Small sites may not amortise VM compilation; large template-heavy sites can benefit. Do not assume every template is admitted.
- **Tracking:** prefer `nift track --batch <manifest|->` for many validated add/ensure/remove/untrack operations. `untrack`/batch `remove` leave content and existing generated output in place; use `nift rm` to remove content and generated output. Large batch additions can still scale with registry size; validate on large projects.
- **Large-project metadata and recovery:** `.nift/public/` caches and tracking metadata are reconstructable derived state. Do not hand-edit cache files; an interrupted build or tracking transaction recovers on the next normal command, and `nift build --all` or `--repair` reconstructs metadata. `NIFT_TRACKED_FULL_VALIDATE=1` forces full source-digest validation. Preserve `.nift` state when transferring caches across machines.

## Tasks, caching and agentic workflows (v4.25)

For build/test orchestration, use Nift's task runner: declare tasks in `.nift/config.json` (or create a task-only project with `nift init --tasks`). `nift run <task>` keeps legacy argument forwarding; use `nift run --roots task1 task2` for multiple roots. Structured tasks support dependencies, inputs/outputs, deterministic content-addressed caching, verified restoration, shared caches across Git worktrees and concurrent in-process deduplication. Cache only deterministic tasks with complete declarations; inspect with `--dry-run`, `--explain`, `--json`, and `nift cache status|verify|prune|clean`. Remote caching is not implemented in v4.25.

- [Tasks overview](https://nift.dev/docs/tasks/overview.html)
- [Named tasks](https://nift.dev/docs/tasks/named-tasks.html)
- [Artifacts and restoration](https://nift.dev/docs/tasks/artifacts.html)
- [Shared caches](https://nift.dev/docs/tasks/shared-caches.html)
- [Security and portability](https://nift.dev/docs/tasks/security.html)

## Native scripting and embedding

For automation or reusable native tooling, Nift can run `.f` files directly (`nift tool.f`), read a program from stdin (`nift -`), or start its persistent shell with plain `nift`. Script land includes native threads, mutexes, async/await, structured process execution, local packages and an explicitly typed C-ABI FFI. Native applications can embed the same parser/runtime through `nift::Engine` or C ABI 1.3; maintained Go/Python/Node/C# bindings remain adapters over that canonical runtime. Keep host `os()` separate from selected `platform()`.

## Important resources

- [Developer resources](https://nift.dev/developers.html)
- [Documentation index](https://nift.dev/docs.html)
- [Installing the Nift CLI](https://nift.dev/docs/installing.html)
- [Getting started](https://nift.dev/docs/getting-started.html)
- [Start with three primitives](https://nift.dev/docs/three-primitives.html)
- [Paths and tracked files](https://nift.dev/docs/paths.html)
- [Incremental builds](https://nift.dev/docs/incremental-builds.html)
- [Contracts](https://nift.dev/docs/contracts.html)
- [Full web applications](https://nift.dev/docs/use-cases/web-apps.html)
- [AI agents and project handovers](https://nift.dev/docs/ai-agents.html)

For a concrete Nift project, read its local `HANDOVER.md`, `.nift/config.json` and `.nift/tracked.json` before making structural changes.

## Existing-project transformation

- [Migrations: faithful product/design/behaviour parity](https://nift.dev/docs/existing-sites.html) — `nift init --migration`.
- [Rewrites: same product and design, new implementation](https://nift.dev/docs/rewrites.html) — experimental `nift init --rewrite`, v4.8.
- [Redesigns: explicit requirements/content, new design and implementation](https://nift.dev/docs/redesigns.html) — experimental `nift init --redesign`, v4.8.

Canonical workbooks: [MIGRATION.md](https://nift.dev/MIGRATION.md), [REWRITE.md](https://nift.dev/REWRITE.md), [REDESIGN.md](https://nift.dev/REDESIGN.md). Source models and interactive islands are independent choices.

- [Task runner examples](https://nift.dev/docs/tasks/examples.html)
