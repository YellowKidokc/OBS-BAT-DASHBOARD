# Popup Hub import receipt

This is a curated import from `Codex-Powershell_GUI` and `CODEX POP UP` for the Obsidian dashboard handoff. It does not replace the existing app, install anything, or mark the legacy scripts ready to execute.

| Input | What landed |
| --- | --- |
| `Codex-Powershell_GUI` | 265 matching files reused from `legacy_source/Codex-Powershell_GUI`, including 256 toolbox files. Added 2 distinct GUI reference files. |
| `CODEX POP UP` | Original launcher and UI, 20 non-runnable catalog entries, and 50 selected Conversion Station reference files. |

The [source manifest](POPUP_SOURCE_MANIFEST.tsv) lists file mappings and SHA-256 after normalizing line endings and removing a UTF-8 BOM. The work started from published commit `83f29c5fca56542faba3276d03619a332a8b8df9`. The source folders, original checkout, and published default branch were not changed.

Conversion Station’s optional external topic router is disconnected in this snapshot. The rest of the station is still reference-only.

## Left out of the public import

- Nested repositories (including David-OS), caches, installed dependencies, screenshots, and personal logs.
- Machine-specific GUI configs and the popup's bulk script inventory and generated classification report. Those are not a portable public starting point.
- Conversion Station inbox/outbox, workspaces, preserved originals, receipts, configs, vendored plugins, and non-project data.
- Code candidates with nonportable contents or credential-like text, and 0 toolbox entries without a verified byte match in the published base. An excluded file was not deleted at its source.

The launcher and GUI are retained for the design. The job of the [implementation handoff](../CODEX_ONLINE_POPUP_HANDOFF.md) is to turn that design into an Obsidian-first interface backed by the current repo, using an explicit action registry.

## Verification

The new Python sources were parsed and the imported popup catalog was checked to have no live actions. On Windows, four of the five existing folder snapshot tests passed. The HTML-escaping test hit a fixture problem before testing the renderer: the fixture asks Windows to create a directory using `<` and `>`. No production or test behavior was changed in this import. The legacy GUI and conversion launchers were not run.
