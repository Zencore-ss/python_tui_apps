# TUI Application Catalog

The repository contains independent applications. Each application has its own source tree, documentation, changelog, dependencies, and package metadata.

| Application | Directory | Launcher |
|---|---|---|
| Filesystem Explorer | `filesystem_explorer/` | `filesystem-explorer` |
| System Observatory | `system_observatory/` | `system-observatory` |
| NetScope | `net_scope/` | `net-scope` |
| LogForge | `log_forge/` | `log-forge` |
	| DiskScope | `disk_scope/` | `disk-scope` |
| TaskForge | `task_forge/` | `task-forge` |
| BinaryScope | `binary_scope/` | `binary-scope` |
| wrench-ledger | `business/` | `wrench-ledger` |

The Termux launcher installer lives in `termux_tui_suite/install_launchers.sh`.

The next packaging layer can consume these independent project manifests and produce a repository-level distribution without merging their runtime boundaries.
