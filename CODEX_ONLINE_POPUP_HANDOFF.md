# Codex Online handoff · Obsidian Popup Dashboard

## What to build

Turn the repo’s existing read-only folder snapshot into the first useful Obsidian dashboard. Recreate the feel of the original **Stratum Popup Hub**, with a dark window, blue selection, a category list on the left, searchable action cards in the middle, and the selected action and output on the right. Organize it by what David is trying to do in Obsidian, not by the language or folder where a script happens to live.

The desired launch is **double-click `START_OBS_DASHBOARD.bat` → choose or confirm a vault → pick an action → see the result**. Dragging a folder onto the launcher should preselect it, without silently starting a scan or granting permanent access. Keep the existing `FOLDER_SNAPSHOT.bat` useful on its own.

## Read these first

1. [Popup experience and action map](docs/POPUP_DASHBOARD_DESIGN.md) — this is the current UX and first-slice scope.
2. [The original popup launcher](legacy_source/CODEX_POP_UP/START_POPUP_HUB.bat) and [its GUI](legacy_source/CODEX_POP_UP/popup_hub.py) — visual and interaction references, not a production runner.
3. [The existing folder snapshot](tools/folder_snapshot.py) and [tests](tests/test_folder_snapshot.py) — reuse the scan and output behavior before adding a wrapper.
4. [Legacy source index](legacy_source/README.md) and [import receipt](docs/POPUP_IMPORT_RECEIPT.md) — where to find the two source families without needing David’s local folders.
5. [Existing product architecture](docs/PRODUCT_ARCHITECTURE.md) and [production handoff](PRODUCTION_CODER_PROMPT.md) — retain their safety and data boundaries. Where they describe a larger first release, use the smaller slice below.

## First implementation slice

- Use the existing local-first architecture. The batch launcher can open the popup-style dashboard in the default browser via a single loopback service. Keep that as the one supported interface for this slice. CustomTkinter is a visual reference, not a required dependency for the new runtime.
- Build the three-pane shell with visible vault/folder context, sensible empty states, keyboard focus, search and category counts. A card says what the action does. Selecting it explains input, expected output, and status. Selecting never runs it.
- Ship three small read-only actions. Reuse **Folder Snapshot** under Folder Actions. Add **File SHA-256** under File Actions and **Inspect Markdown** under Markdown Actions, surfacing headings and frontmatter presence or parse errors without editing the note. If an existing action already does the work safely, wrap it instead of building another implementation.
- Add a short job history and plain-English errors. The right pane should show the exact scope for the last run, whether it completed or failed, and where the report is. Store job data outside the selected vault.
- Add the next action cards with a visible **Planned** or **Needs review** state. Do not make a dead button look enabled. Do not implement every imported script, Obsidian plugin, API station, or conversion flow in this slice.

## Contract to preserve

- Choose an input explicitly. Resolve and check permitted roots on the backend, including symlink and junction boundaries. Use an internal action ID and typed arguments. Do not accept executable paths, raw commands, or shell expressions from the browser or mere discovery.
- Keep the server local. Verify local-only host/origin controls for requests that can affect files or jobs. Do not auto-install startup hooks, plugins, or background watchers.
- For any later file-changing action, require a preview tied to its scope and options, an explicit apply step, a stale-preview rejection, and a receipt with the actual result. Keep deletion and automatic publishing off. Never overwrite a collision silently.
- Treat imported scripts as source candidates, not capabilities. Do not copy the original popup’s single-click generic runner, free-form argument box, execution-policy bypass, or keyword-based safety grading into production.
- Keep API calls, secrets, vault content, runtime outputs and machine-specific settings out of git. No cloud access for ordinary file actions.

## Definition of done

1. Existing snapshot tests pass. On Windows the current HTML-escaping test fails at fixture setup because NTFS rejects angle brackets. Make the fixture portable without weakening the escaping assertion. Add tests for approved-root validation and the read-only action registry, Markdown inspection, and an action that is unavailable or fails.
2. Use a disposable vault fixture with spaces and Unicode, a root plus nested notes, a hidden folder and a junction pointing outside. Show all three actions; prove no vault bytes changed and no external link target was scanned. Clicks on disabled cards must not launch a process.
3. From a fresh checkout, document setup, start and stop steps. Test double-click and drag-and-drop on Windows if available. If the online environment cannot run a Windows GUI, say exactly what remains unverified and provide a short Windows smoke test, including the UNC case.
4. Provide a screenshot or a supported preview of the three-pane dashboard and a concise implementation report. Stop after this vertical slice works. Leave legacy sources and the existing default branch history intact.

**When in doubt:** keep the popup experience, use the current architecture, and make one safe action flow real end to end before adding scope.
