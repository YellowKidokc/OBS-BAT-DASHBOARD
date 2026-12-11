# Stratum Popup Hub reference

`START_POPUP_HUB.bat` and `popup_hub.py` are the original launcher and CustomTkinter design. The left rail groups actions, the middle lists matching cards, and the right shows the selected action and output. To view the shell on Windows, install `customtkinter` in a Python environment and run `python popup_hub.py` from that environment. The original batch launcher expects `py -3` to find Python with CustomTkinter installed.

The included 20 catalog entries are browse-only. Their machine paths and arguments are omitted, every action is disabled, and nothing is mapped to a live script. The old runner is not an implementation reference. Do not enable entries against your vault.

`ConversionStation` holds selected legacy conversion sources for review. They are not wired into the popup or production dashboard. Do not use their setup or install launchers as production commands. Local state, runtime configuration, samples, and outputs are not part of this checkout.

Start new implementation work with the [Codex Online handoff](../../CODEX_ONLINE_POPUP_HANDOFF.md).
