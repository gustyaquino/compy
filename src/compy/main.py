from __future__ import annotations

import argparse
import json
import logging
import os
import webbrowser
from datetime import datetime
from typing import Optional

from compy.analyzer    import analyze_file_across_projects
from compy.exporters   import export_csv, export_unified_diffs
from compy.html_report import export_html_report

log = logging.getLogger(__name__)

_DEFAULT_CONFIG = os.path.join(os.getcwd(), "config.json")


def _load_config(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _parse_args(config: dict, config_path: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare a file across multiple project roots with multi-way line-level diff.",
        epilog=f"Defaults are read from {config_path}. CLI flags override them.",
    )
    parser.add_argument("--config",     default=None, metavar="PATH",
                        help="Path to config file (default: config.json in the current directory).")
    parser.add_argument("--base-dir",   default=None,
                        help="Path to the folder containing all project directories.")
    parser.add_argument("--file-path",  default=None,
                        help="Relative file path inside each project.")
    parser.add_argument("--projects",   default=None, nargs="+", metavar="PROJECT",
                        help="Override the project list from config.json.")
    parser.add_argument("--encoding",   default=None,
                        help="File encoding for reading project files (default: utf-8).")
    parser.add_argument("--output-dir", default=None, metavar="PATH",
                        help="Base directory for run outputs (default: ./results/).")
    parser.add_argument("--diffs",      action="store_true",
                        help="Export pairwise .diff files (off by default).")
    parser.add_argument("--no-csv",     action="store_true",
                        help="Skip the CSV summary export.")
    parser.add_argument("--open",       action="store_true",
                        help="Open the HTML report in the default browser after generation.")
    parser.add_argument("--quiet",      action="store_true",
                        help="Suppress informational output; show only warnings and errors.")
    args = parser.parse_args()

    args.base_dir  = args.base_dir  or config.get("base_dir")
    args.file_path = args.file_path or config.get("file_path")
    args.projects  = args.projects  or config.get("projects") or []
    args.encoding  = args.encoding  or config.get("encoding") or "utf-8"

    missing = [f"--{k}" for k, v in [("base-dir", args.base_dir), ("file-path", args.file_path)] if not v]
    if missing:
        parser.error(f"Missing required value(s): {', '.join(missing)} — set them via CLI or config.json")
    if not args.projects:
        parser.error("No projects defined — add a 'projects' list to config.json or use --projects")

    return args


def _print_console_report(results: list[dict], groups: dict) -> None:
    col_hdr = (
        f"{'Project':<12} | {'Status':<18} | {'Hash':<14} | "
        f"{'Diff vs Common':<16} | {'Size (bytes)':<13} | {'Last Modified':<20} | Target Path"
    )
    log.info(col_hdr)
    log.info("-" * len(col_hdr))
    for row in results:
        log.info(
            "%-12s | %-18s | %-14s | %-16s | %-13s | %-20s | %s",
            row["Project"],
            row["Status"],
            row["Content Hash"],
            row["Diff vs Most Common"],
            str(row["File Size (bytes)"]),
            row["Last Modified"],
            row["Target Path"],
        )

    log.info("")
    log.info("=" * 50)
    log.info("IDENTICAL PROJECT GROUPS")
    log.info("=" * 50)
    clusters = {h: ps for h, ps in groups.items() if len(ps) > 1}
    if clusters:
        for file_hash, projects in clusters.items():
            log.info("  [%s]  %s", file_hash, ", ".join(projects))
    else:
        log.info("  No matching groups — all projects have unique versions.")

    anomalies = [r for r in results if r["Status"] in ("MISSING", "UNREADABLE")]
    if anomalies:
        log.warning("")
        log.warning("[!] Projects with read issues:")
        for r in anomalies:
            log.warning("    %-12s  %s  —  %s", r["Project"], r["Status"], r["Target Path"])


def main() -> None:
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config", default=None)
    pre.add_argument("--quiet",  action="store_true")
    pre_args, _ = pre.parse_known_args()

    logging.basicConfig(
        level=logging.WARNING if pre_args.quiet else logging.INFO,
        format="%(message)s",
    )

    config_path = pre_args.config or os.path.join(os.getcwd(), "config.json")
    config      = _load_config(config_path)
    args        = _parse_args(config, config_path)

    if args.quiet:
        logging.getLogger().setLevel(logging.WARNING)

    results, groups, file_infos = analyze_file_across_projects(
        args.base_dir, args.projects, args.file_path, encoding=args.encoding
    )

    _print_console_report(results, groups)

    timestamp = datetime.now().strftime("%Y%m%d%H%M")
    base_out  = args.output_dir or os.path.join(os.getcwd(), "results")
    run_dir   = os.path.join(base_out, timestamp)
    os.makedirs(run_dir, exist_ok=True)

    if not args.no_csv:
        path = export_csv(results, run_dir)
        log.info("\n[CSV]  %s", os.path.abspath(path))

    available = [p for p in args.projects if file_infos[p]["status"] == "OK"]
    if args.diffs:
        log.info("\n[DIFFS]")
        export_unified_diffs(file_infos, available, args.file_path, run_dir)
    else:
        log.info("\n[DIFFS] Skipped (pass --diffs to export pairwise .diff files)")

    log.info("\n[HTML]")
    html_path: Optional[str] = export_html_report(
        file_infos, args.projects, args.file_path, run_dir
    )

    log.info("\n[DONE] Results saved to: %s\n", run_dir)

    if args.open and html_path:
        webbrowser.open(html_path)
