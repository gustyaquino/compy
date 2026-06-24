from __future__ import annotations

import difflib


def compute_diff_summary(ref_lines: list[str], target_lines: list[str]) -> tuple[int, int]:
    """Return (added, removed) line counts of target relative to ref."""
    diff = list(difflib.unified_diff(ref_lines, target_lines, lineterm=""))
    added   = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))
    return added, removed


def build_aligned_rows(file_infos: dict, available_projects: list[str]) -> list[dict]:
    """
    Multi-way line alignment anchored on the first available project.

    Each non-anchor project is diffed against the anchor with SequenceMatcher.
    Insertion blocks that appear in multiple projects at the same anchor position
    are sub-aligned together so matching lines share the same output row instead
    of producing a per-project staircase.

    Returns a list of dicts  {project: line_str | None}  for every output row.
    """
    if not available_projects:
        return []

    anchor       = available_projects[0]
    anchor_lines = file_infos[anchor]["lines"]

    proj_maps    = {}   # {project: {anchor_idx: proj_line | None}}
    proj_inserts = {}   # {project: {anchor_idx: [lines inserted before that anchor line]}}
    proj_post    = {}   # {project: [lines that appear past the end of the anchor]}

    for project in available_projects[1:]:
        proj_lines = file_infos[project]["lines"]
        matcher    = difflib.SequenceMatcher(None, anchor_lines, proj_lines, autojunk=False)
        a2p        = {}
        ins        = {}
        post       = []

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for k in range(i2 - i1):
                    a2p[i1 + k] = proj_lines[j1 + k]
            elif tag == "replace":
                sl = proj_lines[j1:j2]
                for k in range(i2 - i1):
                    a2p[i1 + k] = sl[k] if k < len(sl) else None
                if len(sl) > (i2 - i1):
                    ins.setdefault(i2, []).extend(sl[i2 - i1:])
            elif tag == "insert":
                if i1 < len(anchor_lines):
                    ins.setdefault(i1, []).extend(proj_lines[j1:j2])
                else:
                    post.extend(proj_lines[j1:j2])
            elif tag == "delete":
                for k in range(i2 - i1):
                    a2p[i1 + k] = None

        proj_maps[project]    = a2p
        proj_inserts[project] = ins
        proj_post[project]    = post

    rows: list[dict] = []

    def _align_and_emit(insert_groups: dict[str, list[str]]) -> None:
        """
        Collect insertion lines from multiple projects at the same anchor
        position and emit merged rows so identical inserted lines are side-by-side.
        """
        active = {p: ls for p, ls in insert_groups.items() if ls}
        if not active:
            return

        if len(active) == 1:
            p, lines = next(iter(active.items()))
            for line in lines:
                row = {q: None for q in available_projects}
                row[p] = line
                rows.append(row)
            return

        sub_anchor = max(active, key=lambda p: len(active[p]))
        sub_lines  = active[sub_anchor]

        sub_maps    = {}
        sub_inserts = {}
        sub_post    = {}

        for p, p_lines in active.items():
            if p == sub_anchor:
                continue
            m     = difflib.SequenceMatcher(None, sub_lines, p_lines, autojunk=False)
            p_map = {}
            p_ins = {}
            p_pst: list[str] = []
            for tag, i1, i2, j1, j2 in m.get_opcodes():
                if tag == "equal":
                    for k in range(i2 - i1):
                        p_map[i1 + k] = p_lines[j1 + k]
                elif tag == "replace":
                    sl = p_lines[j1:j2]
                    for k in range(i2 - i1):
                        p_map[i1 + k] = sl[k] if k < len(sl) else None
                    if len(sl) > (i2 - i1):
                        p_ins.setdefault(i2, []).extend(sl[i2 - i1:])
                elif tag == "insert":
                    if i1 < len(sub_lines):
                        p_ins.setdefault(i1, []).extend(p_lines[j1:j2])
                    else:
                        p_pst.extend(p_lines[j1:j2])
                elif tag == "delete":
                    for k in range(i2 - i1):
                        p_map[i1 + k] = None
            sub_maps[p]    = p_map
            sub_inserts[p] = p_ins
            sub_post[p]    = p_pst

        for i, sub_line in enumerate(sub_lines):
            for p in active:
                if p == sub_anchor:
                    continue
                for ins_line in sub_inserts.get(p, {}).get(i, []):
                    row = {q: None for q in available_projects}
                    row[p] = ins_line
                    rows.append(row)
            row = {q: None for q in available_projects}
            row[sub_anchor] = sub_line
            for p in active:
                if p == sub_anchor:
                    continue
                row[p] = sub_maps[p].get(i)
            rows.append(row)

        for p in active:
            if p == sub_anchor:
                continue
            for line in sub_post.get(p, []):
                row = {q: None for q in available_projects}
                row[p] = line
                rows.append(row)

    for i, anchor_line in enumerate(anchor_lines):
        _align_and_emit({p: proj_inserts[p].get(i, []) for p in available_projects[1:]})

        row = {p: None for p in available_projects}
        row[anchor] = anchor_line
        for project in available_projects[1:]:
            row[project] = proj_maps[project].get(i)
        rows.append(row)

    _align_and_emit({p: proj_post[p] for p in available_projects[1:]})

    return rows
