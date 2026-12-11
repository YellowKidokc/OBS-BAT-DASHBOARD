# Dashboard boundaries and Windows smoke test

The dashboard is a single IPv4 loopback service on a dynamically chosen port.
Use the launcher URL, including its fragment on first open. A per-process token
protects job, vault and report routes. The server also checks Host on all routes
and exact Origin on job and vault POSTs. No startup hooks, background watchers,
Obsidian plugins or runnable legacy imports are installed.

Vault approval is in memory for that process. Choose a real folder and provide
targets relative to it. The server rejects parent traversal and symbolic links,
junctions and other reparse points along selected paths. The snapshot reports
links as boundaries without reading their targets. These checks are for normal
desktop use, not protection against a local process racing to replace files or
directories during inspection. Do not run it as an elevated user.

Per-job outputs and scope are saved under
`%LOCALAPPDATA%\ObsidianVaultDashboard\jobs` on Windows or
`~/.local/share/ObsidianVaultDashboard/jobs` elsewhere, never inside the
confirmed vault. Use `--data-dir` to choose another separate location. The
dashboard shows the ten latest jobs. Saved job directories are retained until
you remove them. Job data can include paths, checksums and heading titles.
The snapshot holds metadata, not file contents, and Markdown reports do not
include note bodies or frontmatter values. Markdown inspection checks YAML
syntax and mapping shape and lists top-level ATX and Setext headings outside
fenced blocks. It does not resolve Obsidian links or parse headings inside
nested Markdown containers.

## Windows smoke test

Linux verification used a symbolic link in place of a Windows junction.
Explorer double-click, drag/drop, actual NTFS junctions, Windows default-browser
launch, UNC access, and the standalone batch launcher remain to be verified on
Windows.

1. After the README setup, create a disposable `Café Vault` with `Welcome.md`,
   `Notes\Étude.md` and a hidden or dot-prefixed folder. Add a heading and YAML
   frontmatter to the nested note. Create a separate directory containing
   `never-scan.md`. From Command Prompt use
   `mklink /J "C:\path\Café Vault\Linked" "C:\path\Outside"`, substituting
   the real fixture paths.
2. Double-click `START_OBS_DASHBOARD.bat`. The default browser should show a
   blank vault field. Paste the fixture's absolute path and confirm. Stop with
   Ctrl+C, then drop the fixture on the batch file. Verify the path is prefilled,
   no new job appears, and Inspect is disabled until confirmed. Clicking a
   Planned or Needs review card should do nothing.
3. Run all three actions. Snapshot should show `Linked` as a boundary without
   listing `never-scan.md`. Try `Linked\never-scan.md` with File SHA-256 and
   verify it fails. Compare the real note hash with PowerShell's
   `Get-FileHash -LiteralPath 'C:\path\Café Vault\Notes\Étude.md'`.
   Markdown should show headings and frontmatter status without rewriting it.
   Verify reports are outside the vault and the fixture files' hashes match
   before and after.
4. Repeat with an accessible disposable share such as
   `\\server\share\Café Vault`. Use Explorer to drag the UNC folder onto the
   launcher and also test pasting that UNC path into the field. Confirm the
   resolved scope stays within the intended share folder, inspect a nested note,
   and check the report location remains local. If the share itself is a
   reparse point, choose a standard SMB share for the test. Ordinary inspection
   does not call cloud services, but reading a UNC folder uses that SMB share.
5. On a local fixture, drag the folder onto `FOLDER_SNAPSHOT.bat` separately.
   Confirm the generated HTML opens and that both HTML and JSON are written
   outside the vault.

## Contract for future write actions

Do not register a mutating action as an Inspect action. A future write must
preview the exact source, destination and options, bind that preview to the
observed state, require a separate explicit Apply, reject stale previews and
collisions, and record a receipt of what actually happened. Deletion and
automatic publishing remain off.

## Folder Structure

Open **Folder Structure** from the dashboard header. Confirm a top folder and
capture to navigate its folders and files. **Save HTML copy** downloads the
same search and expandable tree without needing the dashboard service. It
contains local paths, including the dashboard launcher shortcut, so review it
before sharing. Ordinary report files link directly where supported, while
launchers and other potentially executable files link only to their containing
folder. The live page opens containing folders for files and never runs them.
Links point to the original files, not copies. Hidden-name folders are shown,
but excluded and linked boundaries are not traversed.

By default Quick Links includes the launch batch, the selected root, and up to
five top-level folders, prioritizing commonly used folders and folders with a
known purpose. To choose your own pins or descriptions, put a
`folder-structure-settings.json` file in the **dashboard jobs directory**, not
inside the folder being mapped. Key it by the confirmed absolute path shown
in the dashboard. Use forward slashes for relative paths in the settings.

```json
{
  "C:\\Vaults\\My Vault": {
    "quick_links": ["Notes", "Projects/Current", "Launch Now.bat"],
    "descriptions": {
      "Notes": "Working notes and reference material.",
      "Projects/Current": "The project I am actively working on.",
      "Launch Now.bat": "Opens this project's local launcher."
    }
  }
}
```

Only captured paths can become custom Quick Links. Recapture after changing
the settings. The top folder and dashboard launch batch remain pinned.


### Create Folder and Rename

1. Capture a disposable folder. Expand a row, then choose **Create Folder** on
   its parent or **Rename** on the item you want to change.
2. Enter one name and select **Preview change**. Check the exact paths shown.
   Previewing (including pressing Enter in the name field) makes no changes.
   Changing the name requires a new preview. Previewing a rename warns that
   the dashboard does not update Obsidian links.
3. Apply using the separate button. Confirm the tree refreshes, renamed file
   contents are intact, and the result displays a receipt path in the jobs
   directory. Download a new HTML copy for the updated tree.
4. To test a stale preview, create a conflicting item in Explorer after
   previewing but before applying. The dashboard must reject the old preview
   without overwriting either item. Also confirm that a link or junction
   boundary never offers a write action.

Previews expire after five minutes and are valid for one attempt. Changing or
reconfirming the root clears them. Rename changes one name in place, not its
parent, and refuses collisions and case-only changes. It runs on Windows and
Linux filesystems that support an atomic no-replace rename. Windows Explorer,
NTFS and UNC behavior still need a Windows check. The dashboard does not rename
the selected root or edit paths inside `.git` or `.obsidian`. There is no delete
action. Receipts are stored outside the captured root with reversal guidance.
If communication stops during Apply, inspect the paths and receipt before
trying again. An intent file without a final receipt does not prove that a
change completed.
