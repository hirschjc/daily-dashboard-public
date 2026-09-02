#!/usr/bin/env python3
"""
write_obsidian_note.py — Safe file writer for the Obsidian vault.

Usage:
    python3 write_obsidian_note.py "Daily Notes/2026-04-02.md" << 'ENDOFNOTE'
    [note content here]
    ENDOFNOTE

    Or with an absolute path (for test compatibility):
    python3 write_obsidian_note.py /absolute/path/to/file.md << 'ENDOFNOTE'
    [note content here]
    ENDOFNOTE

Accepts the target path as sys.argv[1]:
  - Relative path (e.g. "Daily Notes/2026-04-02.md"): resolved relative to the
    Obsidian vault root (../../Obsidian relative to this script's location).
  - Absolute path: used as-is (for test compatibility).

Reads content from stdin — no shell quoting involved, so single quotes,
double quotes, backticks, $variables, and backslashes are all safe.

Exits 0 on success, non-zero on any failure.
Prints "Written: /absolute/path (NNNN bytes)" to stdout on success.
"""

import os
import sys


def main():
    if len(sys.argv) < 2:
        print("Usage: write_obsidian_note.py <target_path>", file=sys.stderr)
        print("  target_path: relative path within Obsidian vault, or absolute path", file=sys.stderr)
        sys.exit(1)

    target_arg = sys.argv[1]

    # Determine absolute path
    if os.path.isabs(target_arg):
        # Absolute path — use as-is (test compatibility)
        abs_path = target_arg
    else:
        # Relative path — resolve against Obsidian vault root
        # Script lives at: DontHurtMe/obsidian-scripts/write_obsidian_note.py
        # Vault root is:   ../../Obsidian  relative to the script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        vault_root = os.path.normpath(os.path.join(script_dir, "..", "..", "Obsidian"))
        abs_path = os.path.normpath(os.path.join(vault_root, target_arg))

    # Read content from stdin
    try:
        content = sys.stdin.read()
    except Exception as e:
        print(f"Error reading stdin: {e}", file=sys.stderr)
        sys.exit(1)

    # Create parent directories if needed
    parent_dir = os.path.dirname(abs_path)
    if parent_dir:
        try:
            os.makedirs(parent_dir, exist_ok=True)
        except Exception as e:
            print(f"Error creating directories for {parent_dir}: {e}", file=sys.stderr)
            sys.exit(1)

    # Write with explicit UTF-8 encoding
    try:
        with open(abs_path, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        print(f"Error writing to {abs_path}: {e}", file=sys.stderr)
        sys.exit(1)

    # Verify write: re-open, read back, check byte count matches
    try:
        with open(abs_path, "r", encoding="utf-8") as f:
            written_content = f.read()
    except Exception as e:
        print(f"Error verifying write (could not re-read {abs_path}): {e}", file=sys.stderr)
        sys.exit(1)

    written_bytes = len(written_content.encode("utf-8"))
    expected_bytes = len(content.encode("utf-8"))

    if written_bytes != expected_bytes:
        print(
            f"Write verification failed: expected {expected_bytes} bytes, "
            f"got {written_bytes} bytes at {abs_path}",
            file=sys.stderr,
        )
        sys.exit(1)

    # Success
    print(f"Written: {abs_path} ({written_bytes} bytes)")
    sys.exit(0)


if __name__ == "__main__":
    main()
