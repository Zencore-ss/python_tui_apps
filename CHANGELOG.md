## [Unreleased]

### Features

- add `business/` app: wrench-ledger, an offline-first invoicing/billing CLI + Textual TUI for a solo mobile bike mechanic (MN sales tax on parts only, quotes, sequential invoices, monthly/hourly reports, md/txt/csv/html export)

## [0.5.0]

### Features

- still testing for proforge intigrstion of svf and pkgf (39d8abd4)

### Fixes

- figuring something out (1e2aa9a0)


## [0.4.1]

### Fixes

- initialize output path locals (608305f5)

### Documentation

- record package builder fix (31596911)


## [0.4.0]

### Features

- allow explicit legacy data migration source (59af6c89)

### Fixes

- handle first-run data migration paths (eb5819f4)
- use portable per-user data storage (a4b6e7ae)


### Fixed

- Fix `termux-create-package` failing with `UnboundLocalError` when `--deb-dir` is supplied.

- Make FieldLog data storage portable and keep writable user data outside the package installation.
- Preserve existing checkout data during the first-launch data-directory transition.


## [0.3.0]

### Features

- package all suite applications (ede6f9ca)
- added a tree view for filesystem explorer (bfc0c18f)
- supercharge filesystem explorer UI (d00793ed)
- expand modular TUI suite (70e26099)

### Fixes

- resolved a conflict during merge (45acc243)
- updated the no-tracking list (2f0264af)
- reliably focus filesystem explorer path input (063e4656)
- make path input usable and protect parent navigation (422d41f6)
- focus filesystem explorer path input (db38325d)
- rebuild filesystem explorer tree safely (013c6408)

### Documentation

- record filesystem explorer 0.2.1 changes (031b7c4c)
- document filesystem explorer upgrades (d1d3b498)
- document filesystem explorer upgrades (8b1abff0)
- define TUI catalog and packaging roadmap (cae2c8f1)

### Maintenance

- bump filesystem explorer to 0.2.1 (5643db43)


## [0.2.0]

### Features

- added a chunker (bebd5ebc)
- preserve or select chunk file extensions (57ca9c91)
- add simple streaming file chunker (543b0a6f)

### Maintenance

- uhm im not sure there was some old stuff then i in8tiated semver-forge semantic verwion control system (f75d8491)


n.n.n / 2026-11-24
==================

  * feat: added a chunker
  * feat: preserve or select chunk file extensions
  * feat: add simple streaming file chunker
  * chore: uhm im not sure there was some old stuff then i in8tiated semver-forge semantic verwion control system
  * chore(init): initialize SemVer Forge project configuration
  * docs: link repository standards
  * docs: add repository agent guidance
  * docs: add repository changelog
  * docs: define project-specific standards
  * Fix expense tracker TUI dispatch
  * docs(work_pay_tracker): add application agent rules
  * docs(time_punch): add application agent rules
  * docs(termux-api-explorer): add application agent rules
  * docs(filesystem_explorer): add application agent rules
  * docs(expense_tracker): add application agent rules
  * docs(cdet): add application agent rules
  * docs(FieldLog): add application agent rules
  * docs: strengthen agent operating rules
  * Fix widget shutdown cleanup
  * Fix TUI entry point argument handling
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * Unify Expense Tracker CLI help identity
  * Unify Expense Tracker entry point and interface dispatch
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * Add Expense Tracker widget entry point
  * Build functional Termux GUI and widget frontend
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * Fix Termux GUI view hierarchy and event API
  * Add top-level Expense Tracker help
  * Fix Termux GUI LinearLayout constructor
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * Fix malformed future import in service backend
  * Fix malformed future import in database backend
  * moved expense_tracker.py original file to archivez folder located at repo root
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * docs(expense-tracker): document gui adapter
  * docs(expense-tracker): document modular architecture
  * refactor(expense-tracker): make entry point dispatch interfaces
  * feat(expense-tracker): add termux gui adapter
  * feat(expense-tracker): add shared backend cli interface
  * refactor(expense-tracker): move textual interface to tui module
  * refactor(expense-tracker): add application package
  * refactor(expense-tracker): add gui package
  * refactor(expense-tracker): add tui package
  * refactor(expense-tracker): add cli package
  * refactor(expense-tracker): extract shared service layer
  * refactor(expense-tracker): extract sqlite persistence
  * refactor(expense-tracker): add transaction models
  * refactor(expense-tracker): centralize application paths
  * refactor(expense-tracker): add backend package
  * reorganized and backed up files in a zip
  * added common logging module for all tui apps to use, added a fs explorer for ternux
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * adding gitignore updates
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * updates
  * updating gitignore and databases
  * updates to time puch app
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * Record Time Punch architecture baseline
  * Add canonical Time Punch authority model
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  * Add repository agent operating rules
  * updating employee enrollment
  * possibly introducing some broken ass code idk updates soon to come
  * added time_punch_package
  * adding more tui apps and updates as they improve
  * added new tui, updated new tui
  * Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps
  *  added two tui apps
  * Update README.md
  * Initial commit
# Changelog

## [0.4.0]

### Features

- still testing for proforge intigrstion of svf and pkgf (39d8abd4)


## [0.3.0]

### Features

- added a tree view for filesystem explorer (bfc0c18f)

### Fixes

- updated the no-tracking list (2f0264af)


## [Unreleased]

### Features

- add termux gui adapter (97e1b1dd)
- add shared backend cli interface (5c8390ac)

### Documentation

- link repository standards (93735ed5)
- add repository agent guidance (f912ebfe)
- add repository changelog (c11eebaa)
- define project-specific standards (28e685fb)
- add application agent rules (12121352)
- add application agent rules (87e57fd2)
- add application agent rules (63e7100c)
- add application agent rules (0972a4ac)
- add application agent rules (f818515f)
- add application agent rules (5acc68f8)
- add application agent rules (0e0d1eb1)
- strengthen agent operating rules (f301edd8)
- document gui adapter (817455b8)
- document modular architecture (068ce70b)

### Maintenance

- initialize SemVer Forge project configuration (32fcd570)
- make entry point dispatch interfaces (b819acff)
- move textual interface to tui module (a244fcae)
- add application package (0ec4c9b3)
- add gui package (b8587b8a)
- add tui package (bace5bb3)
- add cli package (c10ff0f8)
- extract shared service layer (10292375)
- extract sqlite persistence (8fdd7114)
- add transaction models (8ecb8ce6)
- centralize application paths (a42a7fa5)
- add backend package (58497adf)

### Other Changes

- Fix expense tracker TUI dispatch (9a10a945)
- Fix widget shutdown cleanup (e5e949b7)
- Fix TUI entry point argument handling (f9a97326)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (55624d97)
- Unify Expense Tracker CLI help identity (43482982)
- Unify Expense Tracker entry point and interface dispatch (74a60d79)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (43fa879b)
- Add Expense Tracker widget entry point (557733bc)
- Build functional Termux GUI and widget frontend (b29705bd)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (9e522a94)
- Fix Termux GUI view hierarchy and event API (4522018f)
- Add top-level Expense Tracker help (d32cb323)
- Fix Termux GUI LinearLayout constructor (379f0af2)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (560b1773)
- Fix malformed future import in service backend (67f89ca7)
- Fix malformed future import in database backend (fc231042)
- moved expense_tracker.py original file to archivez folder located at repo root (348c663f)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (412d4d47)
- reorganized and backed up files in a zip (1227b80d)
- added common logging module for all tui apps to use, added a fs explorer for ternux (93d28e6e)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (d3549b2c)
- adding gitignore updates (db6382e1)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (50aa4da7)
- updates (5845cb15)
- updating gitignore and databases (bac5df9d)
- updates to time puch app (33b05bef)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (5ba436bd)
- Record Time Punch architecture baseline (ff30db53)
- Add canonical Time Punch authority model (dd62981a)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (df8e9ec9)
- Add repository agent operating rules (f4babd38)
- updating employee enrollment (616f3ccd)
- possibly introducing some broken ass code idk updates soon to come (63d18016)
- added time_punch_package (97306a25)
- adding more tui apps and updates as they improve (ccd58633)
- added new tui, updated new tui (74fb98e1)
- Merge branch 'main' of github.com:GR00T-User-706/python_tui_apps (38228280)
- added two tui apps (5d302ef3)
- Update README.md (1794d5da)
- Initial commit (a024b684)


## [0.2.0]

### Features

- supercharge filesystem explorer UI (d00793ed)
- expand modular TUI suite (70e26099)
- added a chunker (bebd5ebc)
- preserve or select chunk file extensions (57ca9c91)
- add simple streaming file chunker (543b0a6f)

### Fixes

- reliably focus filesystem explorer path input (063e4656)
- make path input usable and protect parent navigation (422d41f6)
- focus filesystem explorer path input (db38325d)
- rebuild filesystem explorer tree safely (013c6408)

### Documentation

- record filesystem explorer 0.2.1 changes (031b7c4c)
- document filesystem explorer upgrades (d1d3b498)
- document filesystem explorer upgrades (8b1abff0)
- define TUI catalog and packaging roadmap (cae2c8f1)

### Maintenance

- bump filesystem explorer to 0.2.1 (5643db43)
- uhm im not sure there was some old stuff then i in8tiated semver-forge semantic verwion control system (f75d8491)


## Unreleased

### Added
- Added System Observatory.
- Added NetScope.
- Added LogForge.
- Added DiskScope.
- Added TaskForge.
- Added BinaryScope.
- Added a Termux launcher installer for the TUI suite.

### Changed
- Reworked Filesystem Explorer into a two-pane navigation and preview interface.
