from __future__ import annotations

import difflib
import json
import logging
import os
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Optional

from compy.differ import build_aligned_rows

log = logging.getLogger(__name__)

_ASSETS_DIR = Path(__file__).parent / "assets"


def _read_asset(filename: str) -> str:
    return (_ASSETS_DIR / filename).read_text(encoding="utf-8")


# ── HTML helpers ─────────────────────────────────────────────────────────────

def html_escape(s: str) -> str:
    if s is None:
        return ""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def char_diff_html(a: str, b: str) -> str:
    """Return HTML for string `a` with characters differing from `b` wrapped in <mark class="char-diff">."""
    if a == b:
        return html_escape(a)
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    parts = []
    for tag, i1, i2, _j1, _j2 in matcher.get_opcodes():
        chunk = html_escape(a[i1:i2])
        if chunk:
            parts.append(chunk if tag == "equal" else f'<mark class="char-diff">{chunk}</mark>')
    return "".join(parts)


# ── Data builders ─────────────────────────────────────────────────────────────

def _classify_row(non_none: list[str], total_projects: int) -> tuple[str, Optional[str]]:
    """Return (row_class, majority_text_stripped)."""
    present = len(non_none)
    if present == total_projects and len(set(non_none)) == 1:
        row_class = "row-same"
    elif present == 1:
        row_class = "row-insert"
    else:
        row_class = "row-diff"
    majority = Counter(non_none).most_common(1)[0][0] if non_none else None
    maj_s    = majority.rstrip("\n\r") if majority else None
    return row_class, maj_s


def _annotate_rows(rows: list[dict], available: list[str]) -> list[tuple]:
    """Pre-compute (row_idx, row, row_class, maj_s) for each non-empty row."""
    out = []
    for idx, row in enumerate(rows, start=1):
        non_none = [row[p] for p in available if row[p] is not None]
        if not non_none:
            continue
        row_class, maj_s = _classify_row(non_none, len(available))
        out.append((idx, row, row_class, maj_s))
    return out


def _build_drawer_data(annotated: list[tuple], available: list[str]) -> dict:
    """Build per-project line lists for the drawer, consuming pre-annotated rows."""
    project_lines: dict = {p: [] for p in available}

    for _idx, row, row_class, maj_s in annotated:
        for p in available:
            val = row[p]
            if val is None:
                project_lines[p].append({"t": None, "r": row_class, "c": "cell-missing"})
            else:
                val_s      = val.rstrip("\n\r")
                is_outlier = row_class == "row-diff" and val_s != maj_s
                ccls       = "cell-outlier" if is_outlier else "cell-value"
                entry      = {"t": val_s, "r": row_class, "c": ccls}
                if is_outlier and maj_s is not None:
                    entry["m"] = maj_s
                project_lines[p].append(entry)

    return project_lines


# ── HTML template fragments ───────────────────────────────────────────────────

_TOOLBAR = """\
<div id="toolbar">
  <button class="tbtn" id="btn-prev" title="Previous difference (Shift+F7)" disabled>&#9650; Prev</button>
  <span id="diff-counter">0 / 0</span>
  <button class="tbtn" id="btn-next" title="Next difference (F7)" disabled>Next &#9660;</button>
  <span class="tsep"></span>
  <button class="tbtn" id="btn-hide-same" title="Toggle identical lines">Hide Identical</button>
  <span class="tsep"></span>
  <div id="stats-bar">
    <span class="stat-same">&#9632; <span id="st-same">0</span> identical</span>
    <span class="stat-diff">&#9632; <span id="st-diff">0</span> diff</span>
    <span class="stat-ins">&#9632;  <span id="st-ins">0</span> only-in-one</span>
  </div>
  <span style="margin-left:auto;font-family:sans-serif;font-size:10px;color:#444">
    Click header to inspect full file
  </span>
</div>"""

_LEGEND = """\
<div class="legend">
  <div class="legend-item"><div class="legend-dot" style="background:#1c3a1c;border:1px solid #2a5a2a"></div>Identical</div>
  <div class="legend-item"><div class="legend-dot" style="background:#2d2d1a;border:1px solid #55552a"></div>Differs &ndash; majority</div>
  <div class="legend-item"><div class="legend-dot" style="background:#3d2c0e;border:1px solid #7a5a20"></div>Differs &ndash; outlier <span style="background:#c07a10;color:#fff8e0;border-radius:2px;padding:0 3px;font-size:10px">char&nbsp;marked</span></div>
  <div class="legend-item"><div class="legend-dot" style="background:#1a2a3d;border:1px solid #2a4a6a"></div>Only in one project</div>
</div>"""

_DRAWER_AND_RULER = """\
<div id="backdrop"></div>
<div id="drawer">
  <div id="drawer-header">
    <div id="drawer-titlebar">
      <span id="drawer-title"></span>
      <button id="drawer-close" title="Close (Esc)">&#x2715;</button>
    </div>
    <div id="drawer-meta"></div>
  </div>
  <div id="drawer-body"></div>
</div>
<div id="ruler"><canvas id="ruler-canvas"></canvas><div id="ruler-vp"></div></div>"""


# ── Main export function ──────────────────────────────────────────────────────

def export_html_report(
    file_infos: dict,
    project_list: list[str],
    file_subpath: str,
    run_dir: str,
) -> Optional[str]:
    """Render and write the multi-way side-by-side HTML report. Returns the output path."""
    available = [p for p in project_list if file_infos[p]["status"] == "OK"]
    if not available:
        log.warning("No readable files found, skipping HTML export.")
        return None

    rows         = build_aligned_rows(file_infos, available)
    annotated    = _annotate_rows(rows, available)
    safe_subpath = file_subpath.replace("/", "_").replace("\\", "_")
    html_path    = os.path.join(run_dir, f"report-{safe_subpath}.html")
    col_pct      = max(1, 90 // len(available))

    project_lines = _build_drawer_data(annotated, available)
    project_meta  = {
        p: {k: file_infos[p][k] for k in ("size", "modified", "hash", "path")}
        for p in available
    }

    css = _read_asset("report.css")
    js  = _read_asset("report.js")

    out = [
        f'<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
        f'<title>Multi-way Comparison</title>\n<style>\n{css}\n</style></head><body>'
    ]

    out.append(
        f'<header>'
        f'<h1>Multi-way Diff &mdash; <code style="color:#ce9178">{html_escape(file_subpath)}</code></h1>'
        f'<span class="hdate">Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
        f' &nbsp;|&nbsp; {len(available)} projects</span>'
        f'</header>'
    )

    out.append(_TOOLBAR)
    out.append(_LEGEND)

    out.append('<table><thead><tr><th class="lineno">#</th>')
    for p in available:
        out.append(
            f'<th class="col-header" style="width:{col_pct}%" '
            f'data-project="{html_escape(p)}">{html_escape(p)}</th>'
        )
    out.append('</tr></thead><tbody>')

    for row_num, row, tr_class, maj_s in annotated:
        out.append(f'<tr class="{tr_class}"><td class="lineno">{row_num}</td>')
        for p in available:
            val = row[p]
            if val is None:
                out.append('<td class="cell-missing"></td>')
            else:
                stripped = val.rstrip("\n\r")
                if tr_class == "row-diff" and stripped != maj_s:
                    cell_html = char_diff_html(stripped, maj_s) if maj_s is not None else html_escape(stripped)
                    out.append(f'<td class="cell-outlier">{cell_html}</td>')
                else:
                    out.append(f'<td class="cell-value">{html_escape(stripped)}</td>')
        out.append('</tr>')

    out.append('</tbody></table>')
    out.append(_DRAWER_AND_RULER)

    js_lines = json.dumps(project_lines, ensure_ascii=False)
    js_meta  = json.dumps(project_meta,  ensure_ascii=False)
    out.append(f'<script>\nconst PROJECT_LINES = {js_lines};\nconst PROJECT_META = {js_meta};\n</script>')
    out.append(f'<script>\n{js}\n</script>\n</body></html>')

    with open(html_path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))

    log.info("  [HTML] %s", os.path.basename(html_path))
    return html_path
