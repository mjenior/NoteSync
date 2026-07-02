# notesync

This is a simple python CLI tool I created to sync my Supernote files from Gdrive locally, then convert them to easily LLM-interpretable txt format.

Requires rclone access configuration as well as setup of Gdrive Supernote syncing.

Sync Supernote `.note` files from a cloud remote via [rclone](https://rclone.org/),
then extract their real-time recognition text to `.txt` files using
[supernote-tool](https://github.com/jya-dev/supernote-tool).

## Prerequisites

1. **rclone** installed and a remote configured:
   ```sh
   rclone config   # set up e.g. a Google Drive remote named "gdrive"
   ```
2. [uv](https://docs.astral.sh/uv/) (manages Python and dependencies)

## Install

```sh
uv tool install .    # installs the notesync command on your PATH
```

Or run it from the project without installing:

```sh
uv run notesync --help
```

## Setup

```sh
notesync init
```

This prompts for:
- the rclone remote path where your Supernote uploads notes (e.g. `gdrive:Supernote/Note`)
- the local directory to sync into
- an optional output directory for `.txt` files (default: alongside each `.note`)

Alternatively, copy `.env.example` to `.env` and edit it by hand.

Config is written to `~/.config/notesync/.env`. A `.env` in the current
directory takes precedence over the user-level file, and real environment
variables override both:

```sh
NOTESYNC_REMOTE=gdrive:Supernote/Note
NOTESYNC_LOCAL_DIR=~/Supernote/notes
NOTESYNC_SYNC_MODE=copy      # "copy" never deletes local files; "sync" mirrors the remote
# NOTESYNC_OUTPUT_DIR=~/Supernote/txt   # default: alongside each .note
NOTESYNC_POLICY=strict       # supernote-tool parsing policy: strict | loose
# NOTESYNC_PAGE_SEPARATOR    # separator between pages; {page} expands to the page number
```

## Usage

```sh
notesync run              # sync then convert (the full pipeline)
notesync sync             # rclone pull only
notesync convert          # convert already-synced notes only
notesync run --dry-run    # preview what would transfer and convert
notesync convert --force  # reconvert everything, ignoring timestamps
```

Conversion is incremental: a `.note` is skipped when its `.txt` already exists
and is newer. Notes created **without** real-time recognition have no text
layer and are skipped with a warning.

## Development

```sh
uv sync          # create .venv and install all dependencies (incl. dev)
uv run pytest
```
