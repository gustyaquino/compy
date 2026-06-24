# compy — Multi-Project File Comparator

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

Compare a single file across **N project directories** side-by-side, with character-level diff highlighting, interactive navigation, and an overview minimap — inspired by WinMerge, built for codebases that share a common file tree across multiple client projects.

---

## Features

- **Multi-way side-by-side HTML report** — all projects in one table, colour-coded by diff status
- **Intra-line character diff** — exact changed characters are highlighted within each cell
- **Prev / Next diff navigation** — jump between diff blocks with toolbar buttons or **F7 / Shift+F7**
- **Overview ruler** — clickable minimap on the right edge showing the full file at a glance
- **Hide Identical Lines** toggle — focus only on what differs
- **Full-file drawer** — click any column header to inspect that project's complete file with diff context
- **CSV summary** — one row per project with status, hash, size, and diff count
- **Pairwise `.diff` files** — optional unified diff export (`--diffs` flag)
- **Per-run output directory** — results are grouped under `results/YYYYMMDDHHMM/`
- **Flexible CLI** — override any config value at runtime; switch config profiles with `--config`
- **Encoding support** — compare files in any encoding via `--encoding` or config.json
- **Browser auto-open** — `--open` launches the report immediately after generation
- **Zero external dependencies** — pure Python standard library

---

## Requirements

Python **3.8+**. No external packages — compy uses the standard library only.

---

## Project structure

```
compy/
├── src/
│   └── compy/                 # Installable package
│       ├── __init__.py        # Package version
│       ├── __main__.py        # Enables `python -m compy`
│       ├── main.py            # CLI entry point and argument parsing
│       ├── reader.py          # File I/O and SHA-256 hashing
│       ├── differ.py          # Diff algorithms (multi-way alignment, diff summary)
│       ├── analyzer.py        # Cross-project orchestration
│       ├── exporters.py       # CSV and .diff file exports
│       ├── html_report.py     # HTML report renderer
│       └── assets/
│           ├── report.css     # Stylesheet (inlined into the HTML report at render time)
│           └── report.js      # Scripts    (inlined into the HTML report at render time)
├── tests/
│   └── test_differ.py         # Unit tests for the diff algorithms
├── results/                   # Default output directory (contents git-ignored)
├── config.json                # Personal config (git-ignored — copy from config.sample.json)
├── config.sample.json         # Committed template
├── pyproject.toml             # Project metadata and package config
├── README.md
└── LICENSE
```

---

## Setup

### 1. Clone the repository

```bash
git clone <repository-url>
cd compy
```

### 2. Create a virtual environment and install

**Windows**

```bat
python -m venv venv
venv\Scripts\activate
pip install -e .
```

**macOS / Linux**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -e .
```

The `-e` flag installs the package in editable mode — changes to source files take effect immediately without reinstalling.

### 3. Configure

```bash
cp config.sample.json config.json   # macOS / Linux
copy config.sample.json config.json  # Windows
```

Open `config.json` and fill in your values (see [Configuration](#configuration) below).

---

## Configuration

`config.json` is your personal settings file and is excluded from version control. `config.sample.json` is the committed template — update it whenever the expected keys change.

**Fields:**

| Field       | Type   | Required | Description                                                           |
| ----------- | ------ | -------- | --------------------------------------------------------------------- |
| `base_dir`  | string | yes      | Absolute path to the folder that **contains** all project directories |
| `file_path` | string | yes      | Relative path to the target file **inside** each project              |
| `projects`  | array  | yes      | List of project directory names to compare                            |
| `encoding`  | string | no       | File encoding for reading project files (default: `utf-8`)            |

**Example — macOS / Linux:**

```json
{
    "base_dir": "/home/user/projects",
    "file_path": "src/utils/helpers.py",
    "projects": ["ProjectA", "ProjectB", "ProjectC"]
}
```

**Example — Windows** (forward slashes work too):

```json
{
    "base_dir": "C:/Dev/Workspaces",
    "file_path": "src/utils/helpers.py",
    "projects": ["ProjectA", "ProjectB", "ProjectC"]
}
```

> `base_dir` + project name + `file_path` forms the full path to each file.  
> e.g. `/home/user/projects/ProjectA/src/utils/helpers.py`

---

## Usage

### Run with config.json defaults

```bash
python -m compy          # recommended (works everywhere after pip install -e .)
compy                    # if the venv is active
```

### Override individual values via CLI flags

```bash
# Compare a different file (base_dir and projects still come from config.json)
python -m compy --file-path "src/models/user.py"

# Compare only a subset of projects
python -m compy --projects ProjectA ProjectB

# Override base directory and file at once
python -m compy --base-dir "/other/projects" --file-path "src/core/auth.py"

# Use a different config profile
python -m compy --config config.client_x.json

# Write results to a custom directory
python -m compy --output-dir "/tmp/compy-runs"

# Compare files encoded in Latin-1 and open the report immediately
python -m compy --encoding latin-1 --open

# Quiet mode — suppress progress output, show only warnings
python -m compy --quiet
```

### Optional flags

| Flag                      | Description                                                                      |
| ------------------------- | -------------------------------------------------------------------------------- |
| `--config <path>`         | Use a different config file instead of the default `config.json`                 |
| `--base-dir <path>`       | Override the base directory from config.json                                     |
| `--file-path <path>`      | Override the target file path from config.json                                   |
| `--projects A B C`        | Override the project list from config.json                                       |
| `--encoding <enc>`        | File encoding for reading project files (e.g. `latin-1`, `utf-8`)               |
| `--output-dir <path>`     | Base directory for run outputs (default: `./results/` relative to cwd)           |
| `--diffs`                 | Also export pairwise `.diff` files for each project that differs from the anchor |
| `--no-csv`                | Skip the CSV summary export                                                      |
| `--open`                  | Open the HTML report in the default browser immediately after generation         |
| `--quiet`                 | Suppress informational output; show only warnings and errors                     |

---

## Output

Each run creates a timestamped subdirectory under `results/`:

```
results/
└── 202606232015/
    ├── report-src_utils_helpers.py.html    # Interactive HTML report (open in any browser)
    ├── result.csv                           # Per-project summary table
    └── diff-ProjectA_vs_ProjectB-....diff  # Only generated with --diffs
```

Open the `.html` file directly in any browser — no server required.

---

## Running tests

After installing with `pip install -e .`:

```bash
python -m pytest tests/           # if pytest is installed
python -m unittest discover tests  # stdlib only, no extra packages
```

---

## HTML report colour coding

| Colour | Meaning                                                                   |
| ------ | ------------------------------------------------------------------------- |
| Green  | Line is identical across all projects                                     |
| Yellow | Line differs — this cell holds the majority value                         |
| Orange | Line differs — this cell is an outlier (changed characters marked inline) |
| Blue   | Line exists in only one project                                           |
