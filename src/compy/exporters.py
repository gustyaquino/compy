from __future__ import annotations

import csv
import difflib
import logging
import os

log = logging.getLogger(__name__)


def export_csv(results: list[dict], run_dir: str) -> str:
    """Write a CSV summary of the per-project analysis and return the file path."""
    path = os.path.join(run_dir, "result.csv")
    fieldnames = [
        "Project", "Status", "Content Hash", "Diff vs Most Common",
        "File Size (bytes)", "Last Modified", "Target Path",
    ]
    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    return path


def export_unified_diffs(
    file_infos: dict,
    available_projects: list[str],
    file_subpath: str,
    run_dir: str,
) -> None:
    """Export a unified .diff file for each project that differs from the anchor (first available)."""
    if len(available_projects) < 2:
        log.warning("Not enough readable files to produce diffs.")
        return

    anchor       = available_projects[0]
    anchor_lines = file_infos[anchor]["lines"]
    safe_subpath = file_subpath.replace("/", "_").replace("\\", "_")

    for project in available_projects[1:]:
        info = file_infos[project]
        if info["hash"] == file_infos[anchor]["hash"]:
            continue
        diff = list(difflib.unified_diff(
            anchor_lines,
            info["lines"],
            fromfile=f"{anchor}/{file_subpath}",
            tofile=f"{project}/{file_subpath}",
            lineterm="",
        ))
        out_path = os.path.join(run_dir, f"diff-{anchor}_vs_{project}-{safe_subpath}.diff")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(diff))
        log.info("  [DIFF] %s vs %s -> %s", anchor, project, os.path.basename(out_path))
