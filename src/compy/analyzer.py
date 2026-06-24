from __future__ import annotations

import logging
import os

from compy.reader import get_file_info
from compy.differ import compute_diff_summary

log = logging.getLogger(__name__)


def analyze_file_across_projects(
    base_dir: str,
    project_list: list[str],
    file_subpath: str,
    encoding: str = "utf-8",
) -> tuple[list, dict, dict]:
    """
    Read the target file from every project, compute hashes, group identical
    versions, and produce a per-project diff summary row.

    Returns:
        report         – list of summary dicts (one per project)
        groups         – {hash: [projects]} grouping of identical files
        file_infos     – {project: info_dict} raw data from reader
    """
    if not os.path.isdir(base_dir):
        raise ValueError(f"base_dir does not exist or is not a directory: {base_dir!r}")

    log.info("")
    log.info("=" * 46)
    log.info("ANALYZING SUBPATH: %s", file_subpath)
    log.info("WORKSPACE DIR:     %s", os.path.abspath(base_dir))
    log.info("=" * 46)
    log.info("")

    file_infos: dict = {}
    groups: dict     = {}

    for project in project_list:
        project_dir = os.path.join(base_dir, project)
        if not os.path.isdir(project_dir):
            log.warning("Project directory not found: %s", project_dir)
        full_path           = os.path.join(project_dir, file_subpath)
        info                = get_file_info(full_path, encoding=encoding)
        info["path"]        = full_path
        file_infos[project] = info
        if info["status"] == "OK":
            groups.setdefault(info["hash"], []).append(project)

    if groups:
        ref_hash  = max(groups, key=lambda h: len(groups[h]))
        ref_lines = file_infos[groups[ref_hash][0]]["lines"]
    else:
        ref_hash  = None
        ref_lines = None

    report = []
    for project in project_list:
        info = file_infos[project]
        if info["status"] == "OK" and ref_lines is not None:
            if info["hash"] == ref_hash:
                status       = "IDENTICAL"
                diff_summary = "="
            else:
                status       = "MODIFIED"
                added, removed = compute_diff_summary(ref_lines, info["lines"])
                diff_summary = f"+{added}/-{removed}"
        elif info["status"] == "OK":
            status       = "OK"
            diff_summary = "N/A"
        else:
            status       = info["status"]
            diff_summary = "N/A"

        report.append({
            "Project":             project,
            "Status":              status,
            "Content Hash":        info["hash"] or "N/A",
            "Diff vs Most Common": diff_summary,
            "File Size (bytes)":   info["size"] if info["size"] is not None else "N/A",
            "Last Modified":       info["modified"] or "N/A",
            "Target Path":         info["path"],
        })

    return report, groups, file_infos
