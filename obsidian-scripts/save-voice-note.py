#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Save Voice Note - Saves cleaned transcription to Obsidian vault.
Called by main.js with: python3 save-voice-note.py <filename> <content> <vault_path> <keep_audio> <temp_file_path> [--frontmatter <json>]
Returns JSON to stdout.
"""

import sys
import os
import json
import shutil
from datetime import datetime
from pathlib import Path


def build_frontmatter(fm_dict: dict) -> str:
    """Build YAML frontmatter block from a dict."""
    lines = ["---"]
    for key, value in fm_dict.items():
        if value is None:
            continue
        if isinstance(value, list):
            lines.append(f"{key}:")
            for item in value:
                lines.append(f"  - {item}")
        else:
            # Quote strings that contain special YAML chars
            val_str = str(value)
            if any(c in val_str for c in [':', '#', '[', ']', '{', '}']):
                val_str = f'"{val_str}"'
            lines.append(f"{key}: {val_str}")
    lines.append("---")
    return "\n".join(lines)


def save_voice_note(filename: str, content: str, vault_path: str, keep_audio: bool,
                    temp_file_path: str, frontmatter: dict = None) -> dict:
    try:
        vault = Path(vault_path)
        save_folder = os.environ.get("VOICE_NOTE_DEFAULT_FOLDER", "Voice Notes")
        notes_dir = vault / save_folder
        notes_dir.mkdir(parents=True, exist_ok=True)

        # Sanitize filename
        safe_name = "".join(c for c in filename if c not in r'\/:*?"<>|').strip() or "Voice Note"

        # Avoid collisions
        dest = notes_dir / f"{safe_name}.md"
        counter = 1
        collision = dest.exists()
        while dest.exists():
            dest = notes_dir / f"{safe_name} ({counter}).md"
            counter += 1

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        audio_line = ""

        if keep_audio and temp_file_path and Path(temp_file_path).exists():
            date_str = datetime.now().strftime("%Y-%m-%d")
            audio_dir = vault / "Voice Recordings" / date_str
            audio_dir.mkdir(parents=True, exist_ok=True)
            audio_dest = audio_dir / f"{safe_name}.webm"
            counter2 = 1
            while audio_dest.exists():
                audio_dest = audio_dir / f"{safe_name}-{counter2}.webm"
                counter2 += 1
            shutil.move(temp_file_path, str(audio_dest))
            audio_line = f"\n**Audio**: [[Voice Recordings/{date_str}/{audio_dest.name}]]"
        elif temp_file_path and Path(temp_file_path).exists():
            Path(temp_file_path).unlink(missing_ok=True)

        # Build note content
        if frontmatter:
            fm_block = build_frontmatter(frontmatter)
            note_content = f"""{fm_block}

# {safe_name}

**Transcribed**: {timestamp}{audio_line}

---

{content}
"""
        else:
            note_content = f"""# {safe_name}

**Transcribed**: {timestamp}
**Source**: Voice Recording{audio_line}

---

{content}
"""
        dest.write_text(note_content, encoding="utf-8")

        return {
            "success": True,
            "filePath": str(dest.relative_to(vault)),
            "collision": collision,
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


def main():
    if len(sys.argv) < 4:
        print(json.dumps({"success": False, "error": "Usage: save-voice-note.py <filename> <content> <vault_path> [keep_audio] [temp_file_path] [--frontmatter <json>]"}))
        sys.exit(1)

    filename = sys.argv[1]
    content = sys.argv[2]
    vault_path = sys.argv[3]
    keep_audio = sys.argv[4] == "1" if len(sys.argv) > 4 else False
    temp_file_path = sys.argv[5] if len(sys.argv) > 5 else ""

    # Parse optional --frontmatter flag
    frontmatter = None
    if "--frontmatter" in sys.argv:
        fm_idx = sys.argv.index("--frontmatter")
        if fm_idx + 1 < len(sys.argv):
            try:
                frontmatter = json.loads(sys.argv[fm_idx + 1])
            except Exception:
                pass

    result = save_voice_note(filename, content, vault_path, keep_audio, temp_file_path, frontmatter)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
