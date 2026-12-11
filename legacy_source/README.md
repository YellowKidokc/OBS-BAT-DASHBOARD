# Legacy source snapshot

This directory is a review snapshot of the standalone `D:\GitHub\Codex-Powershell_GUI` repository so an online implementation agent can inspect the existing GUI, file actions, launchers, recovered tools, prompts, and inventories from one repository.

Snapshot policy:

- Included: source, documentation, launchers, configuration examples, templates, inventories, and recovered tool folders.
- Excluded: `.git`, `__pycache__`, `*.pyc`, and runtime `receipts`.
- No live API credentials were intentionally included.
- Files under `Reusable_Tools_From_Theophysics` remain reference candidates and are not automatically production-ready.
- The original repository remains the provenance authority for its commit history.

Do not enable or consolidate these tools merely because they are present. Follow the inventory, fixture-testing, preview, approval, receipt, and recovery requirements in `ONE_MASTER_PROMPT_FOR_ONLINE_CODER.md`.

## Popup handoff sources

- [Stratum Popup Hub](CODEX_POP_UP/README.md) holds the original three-pane UI and launcher, a catalog with all actions disabled, and selected conversion sources.
- [Existing PowerShell GUI](Codex-Powershell_GUI/) remains the index for the shared GUI and reusable tools.

- [Pipeline GUI variants](Pipeline-Codex-Powershell_GUI/) preserves distinct versions taken from the pipeline copy. Use the existing standalone directory for the shared GUI and toolbox.

See the [import receipt](../docs/POPUP_IMPORT_RECEIPT.md) for provenance, duplicate detection, and what stayed local. New code should follow the [Codex Online handoff](../CODEX_ONLINE_POPUP_HANDOFF.md).
