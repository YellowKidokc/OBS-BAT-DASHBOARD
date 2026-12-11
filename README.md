# Obsidian Vault Operations Dashboard

## Obsidian Popup Dashboard handoff

For the next implementation pass, start with the [Codex Online handoff](CODEX_ONLINE_POPUP_HANDOFF.md) and the [Obsidian action map](docs/POPUP_DASHBOARD_DESIGN.md). The original [Stratum Popup Hub](legacy_source/CODEX_POP_UP/README.md) is included as a visual reference. The current folder snapshot stays the production starting point.

Production control surface for the Faith Through Physics Obsidian vault and its automation engine.

This repository is the clean implementation and handoff location. The existing engine remains the source inventory until its actions are tested and deliberately adopted.

## Product goal

Double-click one launcher and open a local HTML dashboard in the default browser. From the dashboard David can inspect vault health, preview and run approved file actions, launch research/API workflows, review job history, and see operational statistics and estimated API costs.

## Core rules

- Local-first and Windows-friendly.
- Dry-run by default.
- Never silently overwrite or delete a file.
- Every mutating job produces a manifest and recovery instructions.
- Existing scripts are inspected and wrapped before replacements are invented.
- API output is a draft until human approval.
- API keys never enter the repository, browser bundle, prompt files, or logs.

## Start here

### Popup dashboard

The first dashboard slice runs locally in your browser. It ships three read-only
actions: **Folder Snapshot**, **File SHA-256**, and **Inspect Markdown**. Planned
cards are visible but disabled. The standalone snapshot launcher still works
without installing dashboard dependencies.

**Windows.** Install Python 3.11 or later with the Windows `py` launcher. In a
terminal at the checkout, install the one dashboard dependency and run the tests:

```bat
py -3 -m pip install -r requirements-dashboard.txt
py -3 -m unittest discover -s tests -v
```

Double-click `START_OBS_DASHBOARD.bat`, or drag one folder onto it to prefill the
vault path. Confirm the path in the browser before running an action. Open a card,
enter a path relative to the confirmed vault (blank means the whole vault for
Folder Snapshot), then press **Inspect**. Selecting a card or confirming a vault
does not run a job.

**Linux/macOS.** From the checkout:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dashboard.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m dashboard.server
```

Use `--vault "/absolute/path/to/a/vault"` to prefill a folder or `--no-open`
to print the launch URL without opening a browser. Use the URL printed by your
launcher. It is local to your computer and contains a session token. Stop the
server with **Ctrl+C** in its terminal (or close the Windows launcher window).
Closing the browser alone does not stop it. A restart requires vault confirmation
again.

Choose **Folder Structure** in the header to build a searchable map down to
the files, with descriptions and quick links. **Save HTML copy** keeps that
map available offline. Capture is read-only and saves outside the selected root.
In the live tree, use **Create Folder** on a parent or **Rename** on an item.
Review the exact paths in **Preview change** before applying. Successful edits
refresh the tree. A saved HTML copy cannot change files.

**Deep Clean** is a separate simulation workbench. Scan a folder, compare the
captured **Actual** tree with **Sandbox**, and stage manual moves or group a
branch by extension. Undo and reset affect only the sandbox. The workbench
does not save plans, call AI, or apply changes to files. See the
[Deep Clean walkthrough](docs/DEEP_CLEAN.md).

See [dashboard data boundaries and Windows smoke test](docs/DASHBOARD_SMOKE_TEST.md).

### Working read-only folder snapshot

On Windows, drag a vault or parent folder onto `FOLDER_SNAPSHOT.bat`. Python 3.11+
with the Windows `py` launcher is required. The launcher opens a self-contained
HTML report and saves JSON alongside it under local application data. No package
installation or internet access is required. The Windows launcher itself still
needs verification on a Windows machine.

For several non-overlapping vaults, use:

```sh
python tools/folder_snapshot.py /path/to/vault-one /path/to/vault-two --output /path/outside-vaults/new-report --open
python -m unittest discover -s tests -v
```

The report includes expandable folders, dot-prefixed and empty folders, counts,
sizes, capture parameters, and visible scan errors. System folders are shown as
excluded boundaries by default; `--include-system` includes their metadata.
Links/junctions are not traversed. File contents are never embedded. A snapshot
is not an atomic backup. Reports contain local paths: review before sharing.

The dashboard reuses this standalone snapshot. Health diagnostics, snapshot
comparison, search/filtering, large-tree paging, and modifying actions remain
unimplemented; the wider specifications below describe future work.

Give [`PRODUCTION_CODER_PROMPT.md`](PRODUCTION_CODER_PROMPT.md) to the implementation agent.

Supporting requirements:

- [`docs/FOLDER_SNAPSHOT_SPEC.md`](docs/FOLDER_SNAPSHOT_SPEC.md)

- [`docs/VAULT_HEALTH_AND_EMERGENCY_SPEC.md`](docs/VAULT_HEALTH_AND_EMERGENCY_SPEC.md)
- [`docs/PRODUCT_ARCHITECTURE.md`](docs/PRODUCT_ARCHITECTURE.md)
- [`docs/API_STATION_SCAFFOLDER_SPEC.md`](docs/API_STATION_SCAFFOLDER_SPEC.md)
- [`docs/PORTABLE_FOLDER_LAUNCHER_SPEC.md`](docs/PORTABLE_FOLDER_LAUNCHER_SPEC.md)
- [`docs/SYNOLOGY_INSTALL_PACKAGE_SPEC.md`](docs/SYNOLOGY_INSTALL_PACKAGE_SPEC.md)
- [`docs/DESKTOP_BRIDGE_SPEC.md`](docs/DESKTOP_BRIDGE_SPEC.md)

## Existing engine to inventory

`C:\Users\David\Documents\faiththruphysics.com\00_SYSTEM\01_SYSTEM_OS\00_VAULT\02_CONTROL\01_ENGINE`

Curated reusable-tool recovery library:

`D:\GitHub\Codex-Powershell_GUI\Reusable_Tools_From_Theophysics`

The recovery library contains its own SHA-256 inventory and adaptation notes. Its contents are reference candidates, not verified production actions.

Existing GUI and safe-action implementation:

`D:\GitHub\Codex-Powershell_GUI`

This standalone repository is the primary implementation reference. Do not develop against the much larger `D:\GitHub\pipeline-workflows\Codex-Powershell_GUI` working copy.

Do not reorganize that directory as part of initial dashboard development.
