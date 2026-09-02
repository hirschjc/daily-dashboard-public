#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Obsidian Meeting Search - Finds meeting notes matching a recording date and keywords.
Called by main.js: python3 obsidian-meeting-search.py "<vault_path>" "<recording_date>" "<keywords_json>"
Returns JSON: { success: true, candidates: [{ path: "...", title: "..." }, ...] }
"""

import sys
import os
import json
import re


def search_meeting_notes(vault_path: str, recording_date: str, keywords: list) -> dict:
    try:
        meetings_dir = os.path.join(vault_path, "Meetings and Events")
        if not os.path.isdir(meetings_dir):
            return {"success": True, "candidates": []}

        candidates = []

        for root, dirs, files in os.walk(meetings_dir):
            for fname in files:
                if not fname.endswith(".md"):
                    continue
                rel_path = os.path.relpath(os.path.join(root, fname), vault_path)
                title = os.path.splitext(fname)[0]

                score = 0
                # Date match in filename
                if recording_date and recording_date in fname:
                    score += 10

                # Keyword matches in filename (2+ keywords = match)
                if keywords:
                    fname_lower = fname.lower()
                    kw_hits = sum(1 for kw in keywords if kw.lower() in fname_lower)
                    if kw_hits >= 2:
                        score += kw_hits

                if score > 0:
                    candidates.append({"path": rel_path, "title": title, "score": score})

        # Sort by score descending, return top 5
        candidates.sort(key=lambda x: x["score"], reverse=True)
        top = [{"path": c["path"], "title": c["title"]} for c in candidates[:5]]

        return {"success": True, "candidates": top}

    except Exception as e:
        return {"success": False, "error": str(e)}


def main():
    if len(sys.argv) < 4:
        print(json.dumps({"success": False, "error": "Usage: obsidian-meeting-search.py <vault_path> <recording_date> <keywords_json>"}))
        sys.exit(1)

    vault_path = sys.argv[1]
    recording_date = sys.argv[2]
    try:
        keywords = json.loads(sys.argv[3])
    except Exception:
        keywords = []

    result = search_meeting_notes(vault_path, recording_date, keywords)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
