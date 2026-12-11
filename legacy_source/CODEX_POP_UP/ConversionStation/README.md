# ConversionStation — All-File Capsule Converter

Drop files in `INBOX`, double-click `1 CONVERT INBOX.bat`, read results in `OUTBOX`.

For an entire folder, use `3 CONVERT A CAPSULE.bat`. It creates one organized,
resumable capsule under `OUTBOX\04_CAPSULES`, with Markdown files, SHA-256
provenance, a CSV manifest, preserved originals, and a review lane. Re-running
the same capsule skips completed hashes and never overwrites prior output.

The station figures out what each file is:

| You drop | It does | Lands in |
|---|---|---|
| PDF, Word, HTML, PowerPoint, Excel, text, images | Converts to Markdown | `OUTBOX\01_MARKDOWN` |
| Audio or video (mp3, m4a, wav, mp4, mov, mkv…) | Transcribes with Whisper | `OUTBOX\02_TRANSCRIPTS` |
| Subtitles (srt, vtt) | Turns into readable prose | `OUTBOX\02_TRANSCRIPTS` |
| Anything it can't handle | Leaves a note | `OUTBOX\90_NEEDS_REVIEW` |

`2 CONVERT A FOLDER.bat` does the same for any folder you paste or drag in.

`3 CONVERT A CAPSULE.bat` is the clean bulk workflow for a full collection.
It retains relative paths and records every unique source in `CAPSULE_MANIFEST.csv`.

Originals are never moved or changed. Everything technical lives in `BACKSIDE`.
