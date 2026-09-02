#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Audio File Manager - Manages temporary and permanent audio files for voice-to-note transcription.
Follows the pattern established in DontHurtMe/obsidian-scripts/
"""

import os
import sys
import uuid
import shutil
from datetime import datetime, timedelta
from pathlib import Path

# Paths relative to this script's location
SCRIPT_DIR = Path(__file__).parent
DONTHURTME_DIR = SCRIPT_DIR.parent
OBSIDIAN_DIR = DONTHURTME_DIR.parent / "Obsidian"

TEMP_AUDIO_DIR = DONTHURTME_DIR / "temp-audio"
VOICE_RECORDINGS_DIR = OBSIDIAN_DIR / "Voice Recordings"


def _ensure_dirs():
    """Ensure required directories exist."""
    TEMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    VOICE_RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)


def save_temp_audio(audio_data: bytes, session_id: str = None) -> dict:
    """
    Save audio bytes to a temporary location.

    Args:
        audio_data: Raw audio bytes (WebM format from browser MediaRecorder)
        session_id: Optional session ID; generated if not provided

    Returns:
        {
            'success': bool,
            'file_path': str,
            'session_id': str,
            'error': str (if failed)
        }
    """
    try:
        _ensure_dirs()

        if not session_id:
            session_id = str(uuid.uuid4())

        file_path = TEMP_AUDIO_DIR / f"{session_id}.webm"

        with open(file_path, "wb") as f:
            f.write(audio_data)

        return {
            "success": True,
            "file_path": str(file_path),
            "session_id": session_id,
        }
    except Exception as e:
        return {
            "success": False,
            "file_path": "",
            "session_id": session_id or "",
            "error": str(e),
        }


def move_to_permanent(temp_path: str, note_filename: str) -> dict:
    """
    Move audio from temp storage to Obsidian/Voice Recordings/{date}/.

    Args:
        temp_path: Path to the temp audio file
        note_filename: Base name for the audio file (without extension)

    Returns:
        {
            'success': bool,
            'permanent_path': str,
            'error': str (if failed)
        }
    """
    try:
        _ensure_dirs()

        temp_file = Path(temp_path)
        if not temp_file.exists():
            return {
                "success": False,
                "permanent_path": "",
                "error": f"Temp file not found: {temp_path}",
            }

        # Organize by date
        date_str = datetime.now().strftime("%Y-%m-%d")
        date_dir = VOICE_RECORDINGS_DIR / date_str
        date_dir.mkdir(parents=True, exist_ok=True)

        # Avoid filename collisions
        dest = date_dir / f"{note_filename}.webm"
        counter = 1
        while dest.exists():
            dest = date_dir / f"{note_filename}-{counter}.webm"
            counter += 1

        shutil.move(str(temp_file), str(dest))

        return {
            "success": True,
            "permanent_path": str(dest),
        }
    except Exception as e:
        return {
            "success": False,
            "permanent_path": "",
            "error": str(e),
        }


def delete_temp_audio(file_path: str) -> dict:
    """
    Delete a specific temp audio file.

    Args:
        file_path: Path to the temp audio file to delete

    Returns:
        {'success': bool, 'error': str (if failed)}
    """
    try:
        path = Path(file_path)
        if path.exists():
            path.unlink()
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


def cleanup_temp_files(older_than_hours: int = 24) -> dict:
    """
    Delete temp audio files older than the specified number of hours.

    Args:
        older_than_hours: Files older than this will be deleted (default: 24)

    Returns:
        {'success': bool, 'deleted_count': int, 'error': str (if failed)}
    """
    try:
        _ensure_dirs()

        cutoff = datetime.now() - timedelta(hours=older_than_hours)
        deleted = 0

        for audio_file in TEMP_AUDIO_DIR.glob("*.webm"):
            try:
                mtime = datetime.fromtimestamp(audio_file.stat().st_mtime)
                if mtime < cutoff:
                    audio_file.unlink()
                    deleted += 1
            except Exception:
                continue  # Skip files we can't process

        return {"success": True, "deleted_count": deleted}
    except Exception as e:
        return {"success": False, "deleted_count": 0, "error": str(e)}


def generate_session_id() -> str:
    """Generate a unique session ID for a recording session."""
    return str(uuid.uuid4())


if __name__ == "__main__":
    # Quick sanity check
    print(f"Temp audio dir:       {TEMP_AUDIO_DIR}")
    print(f"Voice recordings dir: {VOICE_RECORDINGS_DIR}")
    result = cleanup_temp_files()
    print(f"Cleanup result: {result}")
