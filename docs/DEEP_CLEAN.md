# Deep Clean

1. Open **Deep Clean** from the dashboard and enter a top folder. **Scan
   folder** takes a metadata-only snapshot, with no automatic or background
   scan. A linked, excluded, or unreadable boundary is shown explicitly.
2. Expand folders or search for a name or relative path. **Actual** stays as
   captured. Use the **Sandbox** controls to pick a file or folder, pick the
   destination, and **Stage move**. Moves retain the item's name. A folder
   cannot be moved into itself or a descendant.
3. To group a branch instead, pick its folder (the top folder is selected by
   default) and click **Group by extension**. The simulation proposes a
   `By Extension` folder in that branch, based on the current Sandbox layout.
   Files with the same final suffix are grouped together regardless of case.
   Dot-only names like `.gitignore` go under `No Extension`. Source folders
   remain in the tree. Cross-folder name collisions are shown and all
   conflicting files are left in place. No links or excluded contents are
   followed.
4. Review exact before-and-after paths in **Simulation Report**. Select an
   earlier step to review it again. **Undo last** reverses one staged step,
   and **Reset sandbox** restores the captured tree.

This first slice keeps the model in browser memory. Leaving the page or
refreshing discards it. The workbench has no Apply control, write endpoint,
prediction service, or AI integration. It does not write receipts or change
the existing Folder Structure editing tools.

## Design references

The River FIS Scan & Pick mockup informed explicit root selection. The
Advanced Workbench and Files Workbench mockups informed the staged selection
controls and Simulation Report. The production workbench substitutes actual
metadata for the mock data and deliberately omits the mockups' commit step.

## Checks

Run the dashboard suite with `python3 -m unittest discover -s tests -v`.
The dependency-free sandbox model checks use `node --test tests/test_deep_clean_model.cjs`.
