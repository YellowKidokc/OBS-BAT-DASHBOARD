# The Popup Hub, aimed at Obsidian

## The useful part of the original

The existing hub is easy to understand without knowing a script name. The left rail answers **what kind of work?**, the middle answers **which action?**, and the right answers **what will it do?**. Keep the dark low-contrast background, blue selected state, category counts, short cards and always-visible result area. Improve the original by showing the selected vault and target near the top and turning executable-path details into a less prominent disclosure.

| Area | Keep from the original | Change for the Obsidian dashboard |
| --- | --- | --- |
| Left rail | Categories and counts; unmistakable selected state | All Actions, File Actions, Folder Actions, Markdown Actions, Obsidian Links & Metadata, Health & Inventory, Conversion, History & Receipts |
| Middle | Search and action cards | Search labels and synonyms people know, like “split note” and “folder size.” Show Read-only, Preview required, or Planned in text. Use a stable ordering instead of a filesystem listing. |
| Right | Selection details, copy/open affordances, output | Show what it reads, what it could change, the folder and options, and the result. Use typed pickers. Keep **Inspect** for read-only work, **Preview** then **Apply** for future writes. |
| Launch | One-click `.bat`, window opens predictably | Launch the one supported frontend with a friendly error if prerequisites are missing. Drop a folder to preselect it. Never launch a legacy action merely by opening the hub. |

## Which actions go where?

| Group | First useful entry | Next candidates | Evidence or caveat |
| --- | --- | --- | --- |
| File Actions | Calculate SHA-256 of a selected file | Preview copy, rename, duplicates by hash | Equal hashes do not grant deletion. Use receipts and collision checks for writes. |
| Folder Actions | Folder Snapshot | Compare two snapshots, folder size, preview scaffold | Use the existing snapshot module. Folder selection is not permission to mutate the vault. |
| Markdown Actions | Inspect headings and frontmatter | Split by heading, combine notes, frontmatter preview | Preview output names and preserve headings, body and line endings. A keyword-based classifier is a recommendation, not canon. |
| Obsidian Links & Metadata | Display as Planned | Wikilink audit, orphan report, tag inventory | Keep existing note link syntax and handle ambiguous identical basenames before offering repairs. |
| Health & Inventory | Link to the existing snapshot view in the first slice | Folder health, inventory search, action availability | Report excluded directories and access errors, never interpret them as zeros. |
| Conversion | Display as Needs review | PDF/HTML to Markdown, capsule conversion | Reference only until dependencies, inputs, limits, privacy and output behavior are verified on fixtures. |
| History & Receipts | Recent read-only runs and output paths | Comparable manifests and undo guidance for writes | Never put receipts in the live vault by default. Do not log secrets or full note bodies. |

## Acceptance example

David drops a folder on the batch file. The dashboard opens and displays the **selected path** without starting a job. He picks **Markdown Actions**, searches for “headings,” and selects **Inspect Markdown**. The right pane asks which note and shows **Read-only**. After clicking **Inspect**, it displays the headings and whether frontmatter parsed, leaves every byte untouched, and gives him one place to find or copy the result.

Keep that flow intact at ordinary desktop sizes and with keyboard-only operation. If the detail pane folds at a narrow width, move focus into it when explicitly opened and return focus on close. Risk must be legible without relying on color alone.

## Decision for this handoff

Preserve the reference programs separately. The popup gives the **interaction model**. The existing PySide6 GUI gives a **catalog and integration reference**. The current OBS-BAT-DASHBOARD folder snapshot is **working code**. Implement against the production repository rather than adapting its new core to an old launcher’s assumptions.
