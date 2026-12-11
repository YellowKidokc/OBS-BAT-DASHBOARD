# ConversionStation Backside

This folder contains the technical and record-keeping side of the station.
Ordinary use should happen through the two batch files at the ConversionStation root.

- `PRESERVED_ORIGINALS`: content-addressed copies of every processed source.
- `RECEIPTS`: one JSON receipt per unique source hash.
- `LOGS`: one run-level JSON record for every button run.
- `STATE`: replaceable internal conversion state.
- `CONFIG`: local configuration.
- `ENGINES`: conversion engine, drop pipeline, readable-prose converter, Obsidian plugins.
- `LAUNCHERS`: setup and advanced tools (SETUP, START/STOP watcher, readable prose, plugin installer).
- `Workspace`: drop-pipeline workspace.
- `README_TECHNICAL.md`: full technical notes.

The station is additive: it does not move, delete, or overwrite source files.
