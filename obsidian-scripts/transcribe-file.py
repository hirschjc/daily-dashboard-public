#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
transcribe-file.py - Transcribe an audio file with optional speaker diarization.

Called by main.js IPC handler:
  python3 transcribe-file.py --file <path> [--diarize] [--no-diarize] [--num-speakers N]

Emits JSON progress events to stdout during processing (one per stage):
  { "stage": "converting",   "message": "Converting to WAV...",        "pct": 10 }
  { "stage": "transcribing", "message": "Transcribing audio...",       "pct": 40 }
  { "stage": "diarizing",    "message": "Identifying speakers...",     "pct": 75 }
  { "stage": "aligning",     "message": "Aligning transcript...",      "pct": 90 }

Final result (last JSON line on stdout):
  {
    "success": true,
    "rawTranscript": "...",
    "speakers": ["Speaker 1", "Speaker 2"],
    "segments": [...],
    "provider": "whisper+pyannote",
    "durationSeconds": 0,
    "tempFilePath": "...",
    "meetingDetection": {
      "isMeeting": false,
      "detectionReason": "none",
      "recordingDate": "2026-04-01",
      "keywords": []
    }
  }
"""

import sys
import os
import json
import argparse
import signal
import subprocess
import shutil
import uuid
from pathlib import Path
from datetime import datetime

# Wrap entire script in top-level error handler so crashes emit JSON instead of tracebacks
def _emit_error_and_exit(msg):
    print(json.dumps({"success": False, "error": msg}), flush=True)
    sys.exit(1)

sys.excepthook = lambda t, v, tb: _emit_error_and_exit(f"{t.__name__}: {v}")

# ---------------------------------------------------------------------------
# Optional imports - graceful degradation if not installed
# ---------------------------------------------------------------------------

try:
    import whisper as openai_whisper
    WHISPER_AVAILABLE = True
except (ImportError, OSError, Exception):
    WHISPER_AVAILABLE = False

try:
    from pyannote.audio import Pipeline as PyannotePipeline
    PYANNOTE_AVAILABLE = True
except (ImportError, OSError, Exception):
    PYANNOTE_AVAILABLE = False

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ACCEPTED_EXTENSIONS = {".m4a", ".mp3", ".mp4", ".wav", ".ogg", ".webm"}
TEMP_AUDIO_DIR = Path(__file__).parent.parent / "temp-audio"
SHORT_SEGMENT_THRESHOLD_SECONDS = 3.0

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

try:
    from dataclasses import dataclass

    @dataclass
    class DiarizationSegment:
        speaker: str
        start: float
        end: float
        text: str

    @dataclass
    class MeetingDetectionResult:
        is_meeting: bool
        detection_reason: str  # "filename_pattern" | "diarization_speakers" | "both" | "none"
        recording_date: str    # "YYYY-MM-DD"
        keywords: list         # tokens from filename useful for Obsidian search

except ImportError:
    # Python < 3.7 fallback
    class DiarizationSegment:
        def __init__(self, speaker, start, end, text):
            self.speaker = speaker
            self.start = start
            self.end = end
            self.text = text

    class MeetingDetectionResult:
        def __init__(self, is_meeting, detection_reason, recording_date, keywords):
            self.is_meeting = is_meeting
            self.detection_reason = detection_reason
            self.recording_date = recording_date
            self.keywords = keywords

# ---------------------------------------------------------------------------
# Temp file cleanup (SIGTERM handler)
# ---------------------------------------------------------------------------

_temp_files_to_cleanup = []


def _cleanup_temp_files():
    """Delete any temp files registered for cleanup."""
    for path in _temp_files_to_cleanup:
        try:
            Path(path).unlink(missing_ok=True)
        except Exception:
            pass


def _sigterm_handler(signum, frame):
    _cleanup_temp_files()
    sys.exit(0)


signal.signal(signal.SIGTERM, _sigterm_handler)

# ---------------------------------------------------------------------------
# Progress emission
# ---------------------------------------------------------------------------

def emit_progress(stage: str, message: str, pct: int):
    """Print a JSON progress event to stdout."""
    print(json.dumps({"stage": stage, "message": message, "pct": pct}), flush=True)


# ---------------------------------------------------------------------------
# Format validation
# ---------------------------------------------------------------------------

def validate_format(filename: str):
    """
    Return None if the extension is accepted, or an error string if not.
    Accepted: .m4a .mp3 .mp4 .wav .ogg .webm
    """
    ext = Path(filename).suffix.lower()
    if ext in ACCEPTED_EXTENSIONS:
        return None
    accepted_str = " ".join(sorted(ACCEPTED_EXTENSIONS))
    return f"Unsupported format: {ext}. Accepted formats: {accepted_str}"


# ---------------------------------------------------------------------------
# ffmpeg conversion
# ---------------------------------------------------------------------------

def _find_ffmpeg():
    """Locate ffmpeg binary, checking common Homebrew paths."""
    return (
        shutil.which("ffmpeg")
        or (os.path.isfile("/opt/homebrew/bin/ffmpeg") and "/opt/homebrew/bin/ffmpeg")
        or (os.path.isfile("/usr/local/bin/ffmpeg") and "/usr/local/bin/ffmpeg")
        or None
    )


def convert_to_wav(input_path: str, session_id: str) -> dict:
    """
    Convert audio file to 16kHz mono WAV using ffmpeg.
    Returns {"success": True, "wav_path": "..."} or {"success": False, "error": "..."}.
    """
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        return {
            "success": False,
            "error": "ffmpeg not found. Install with: brew install ffmpeg",
            "stage": "converting",
        }

    TEMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    wav_path = str(TEMP_AUDIO_DIR / f"{session_id}.wav")

    try:
        result = subprocess.run(
            [ffmpeg, "-y", "-i", input_path, "-ac", "1", "-ar", "16000", wav_path],
            capture_output=True,
            timeout=300,
        )
        if result.returncode != 0:
            err = result.stderr.decode("utf-8", errors="replace").strip()
            return {"success": False, "error": f"ffmpeg error: {err}", "stage": "converting"}
        _temp_files_to_cleanup.append(wav_path)
        return {"success": True, "wav_path": wav_path}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "ffmpeg timed out after 300s", "stage": "converting"}
    except Exception as e:
        return {"success": False, "error": str(e), "stage": "converting"}


# ---------------------------------------------------------------------------
# Transcription — yap first (on-device), Whisper fallback
# ---------------------------------------------------------------------------

def _find_yap():
    """Locate yap binary, checking common Homebrew paths."""
    return (
        shutil.which("yap")
        or (os.path.isfile("/usr/local/bin/yap") and "/usr/local/bin/yap")
        or (os.path.isfile("/opt/homebrew/bin/yap") and "/opt/homebrew/bin/yap")
        or None
    )


def transcribe_with_yap(audio_path: str) -> dict:
    """
    Transcribe using yap CLI (on-device, macOS, no API key needed).
    Pre-converts to mono 16kHz m4a via ffmpeg so yap handles large/stereo files reliably.
    """
    yap = _find_yap()
    if not yap:
        return {"success": False, "error": "yap not found", "stage": "transcribing"}

    # Pre-convert to mono 16kHz m4a — yap handles this much faster than stereo/high-rate files
    ffmpeg = _find_ffmpeg()
    converted_path = None
    if ffmpeg:
        try:
            TEMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            converted_path = str(TEMP_AUDIO_DIR / f"yap_{uuid.uuid4().hex[:8]}.m4a")
            conv = subprocess.run(
                [ffmpeg, "-y", "-i", audio_path, "-ac", "1", "-ar", "16000",
                 "-c:a", "aac", "-b:a", "64k", converted_path],
                capture_output=True, timeout=300,
            )
            if conv.returncode != 0:
                converted_path = None  # fall back to original
            else:
                _temp_files_to_cleanup.append(converted_path)
        except Exception:
            converted_path = None

    target = converted_path or audio_path

    try:
        result = subprocess.run(
            [yap, "transcribe", "--txt", target],
            capture_output=True, text=True, timeout=1200,
        )
        if result.returncode != 0:
            err = result.stderr.strip() or f"yap exited with code {result.returncode}"
            return {"success": False, "error": f"yap error: {err}", "stage": "transcribing"}
        text = result.stdout.strip()
        if not text:
            return {"success": False, "error": "yap returned empty transcription", "stage": "transcribing"}
        return {"success": True, "text": text, "segments": [], "provider": "yap"}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "yap timed out after 1200s", "stage": "transcribing"}
    except Exception as e:
        return {"success": False, "error": str(e), "stage": "transcribing"}


def transcribe_with_whisper(wav_path: str) -> dict:
    """
    Fallback: transcribe using local openai-whisper model (returns timestamps for diarization alignment).
    Returns {"success": True, "segments": [...], "text": "...", "provider": "whisper"} or error dict.
    """
    if not WHISPER_AVAILABLE:
        return {
            "success": False,
            "error": "openai-whisper not installed. Run: pip install openai-whisper",
            "stage": "transcribing",
        }
    try:
        model = openai_whisper.load_model("base")
        # Emit periodic heartbeat updates during transcription so the UI knows it's still running
        import threading
        _stop_heartbeat = threading.Event()
        def _heartbeat():
            elapsed = 0
            while not _stop_heartbeat.wait(15):
                elapsed += 15
                m, s = divmod(elapsed, 60)
                emit_progress("transcribing", f"Transcribing audio... ({m}:{s:02d})", 40)
        hb = threading.Thread(target=_heartbeat, daemon=True)
        hb.start()
        try:
            result = model.transcribe(wav_path, verbose=False)
        finally:
            _stop_heartbeat.set()
        return {
            "success": True,
            "text": result.get("text", ""),
            "segments": result.get("segments", []),
            "provider": "whisper",
        }
    except Exception as e:
        return {"success": False, "error": str(e), "stage": "transcribing"}


def transcribe_audio(audio_path: str) -> dict:
    """
    Transcribe audio using Whisper (primary) or yap (fallback for short files).
    """
    if WHISPER_AVAILABLE:
        ext = Path(audio_path).suffix.lower()
        if ext != ".wav":
            ffmpeg = _find_ffmpeg()
            if not ffmpeg:
                return {"success": False, "error": "ffmpeg not found. Install with: brew install ffmpeg", "stage": "converting"}
            TEMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            wav_path = str(TEMP_AUDIO_DIR / f"whisper_{uuid.uuid4().hex[:8]}.wav")
            try:
                conv = subprocess.run(
                    [ffmpeg, "-y", "-i", audio_path, "-ac", "1", "-ar", "16000", wav_path],
                    capture_output=True, timeout=300,
                )
                if conv.returncode != 0:
                    err = conv.stderr.decode("utf-8", errors="replace").strip()[-200:]
                    return {"success": False, "error": f"ffmpeg conversion failed: {err}", "stage": "converting"}
                _temp_files_to_cleanup.append(wav_path)
            except Exception as e:
                return {"success": False, "error": f"ffmpeg exception: {e}", "stage": "converting"}
            return transcribe_with_whisper(wav_path)
        else:
            return transcribe_with_whisper(audio_path)

    # Whisper not available — fall back to yap (short files only)
    return transcribe_with_yap(audio_path)


# ---------------------------------------------------------------------------
# pyannote diarization
# ---------------------------------------------------------------------------

def diarize(wav_path: str, num_speakers=None) -> dict:
    """
    Run speaker diarization using pyannote.audio.
    Returns {"success": True, "segments": [DiarizationSegment, ...]} or error dict.
    """
    if not PYANNOTE_AVAILABLE:
        return {
            "success": False,
            "error": "pyannote.audio not installed. Run: pip install pyannote.audio",
            "stage": "diarizing",
            "fallback": True,
        }
    try:
        pipeline = PyannotePipeline.from_pretrained("pyannote/speaker-diarization-3.1")
        kwargs = {}
        if num_speakers:
            kwargs["num_speakers"] = num_speakers
        diarization = pipeline(wav_path, **kwargs)

        segments = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            segments.append(
                DiarizationSegment(
                    speaker=speaker,
                    start=turn.start,
                    end=turn.end,
                    text="",
                )
            )
        return {"success": True, "segments": segments}
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "stage": "diarizing",
            "fallback": True,
        }


# ---------------------------------------------------------------------------
# Segment utilities
# ---------------------------------------------------------------------------

def merge_short_segments(segments: list, threshold: float = SHORT_SEGMENT_THRESHOLD_SECONDS) -> list:
    """
    Merge segments shorter than `threshold` seconds into an adjacent same-speaker segment.
    Consecutive segments from the same speaker are also merged.
    """
    if not segments:
        return segments

    merged = [segments[0]]
    for seg in segments[1:]:
        prev = merged[-1]
        duration = seg.end - seg.start
        same_speaker = seg.speaker == prev.speaker
        short = duration < threshold

        if same_speaker or short:
            merged[-1] = DiarizationSegment(
                speaker=prev.speaker,
                start=prev.start,
                end=seg.end,
                text=(prev.text + " " + seg.text).strip(),
            )
        else:
            merged.append(seg)
    return merged


def align_whisper_to_diarization(whisper_segments: list, diar_segments: list) -> list:
    """
    Assign Whisper text to diarization segments by timestamp overlap.
    Returns updated diarization segments with text filled in.
    """
    result = []
    for diar in diar_segments:
        texts = []
        for ws in whisper_segments:
            ws_start = ws.get("start", 0)
            ws_end = ws.get("end", 0)
            if ws_start < diar.end and ws_end > diar.start:
                texts.append(ws.get("text", "").strip())
        result.append(
            DiarizationSegment(
                speaker=diar.speaker,
                start=diar.start,
                end=diar.end,
                text=" ".join(texts).strip(),
            )
        )
    return result


def _distribute_text_to_segments(full_text: str, diar_segments: list) -> list:
    """
    When only plain text is available (yap, no timestamps), distribute words
    across diarization segments proportionally by duration.
    """
    if not diar_segments or not full_text.strip():
        return diar_segments

    words = full_text.split()
    total_duration = sum(max(s.end - s.start, 0.01) for s in diar_segments)
    result = []
    word_idx = 0

    for seg in diar_segments:
        seg_duration = max(seg.end - seg.start, 0.01)
        proportion = seg_duration / total_duration
        word_count = max(1, round(len(words) * proportion))
        seg_words = words[word_idx:word_idx + word_count]
        word_idx += word_count
        result.append(DiarizationSegment(
            speaker=seg.speaker,
            start=seg.start,
            end=seg.end,
            text=" ".join(seg_words),
        ))

    # Attach any remaining words to the last segment
    if word_idx < len(words) and result:
        last = result[-1]
        result[-1] = DiarizationSegment(
            speaker=last.speaker, start=last.start, end=last.end,
            text=(last.text + " " + " ".join(words[word_idx:])).strip()
        )
    return result


def format_segment(segment, speaker_map: dict) -> str:
    """
    Format a DiarizationSegment as a paragraph block:
      **DisplayName [HH:MM:SS]**
      <text>
    """
    display_name = speaker_map.get(segment.speaker, segment.speaker)
    total_seconds = int(segment.start)
    hh = total_seconds // 3600
    mm = (total_seconds % 3600) // 60
    ss = total_seconds % 60
    timestamp = f"{hh:02d}:{mm:02d}:{ss:02d}"
    return f"**{display_name} [{timestamp}]**\n{segment.text}"


def build_raw_transcript(segments: list, speaker_map: dict) -> str:
    """Join formatted segments with blank lines between them."""
    blocks = [format_segment(s, speaker_map) for s in segments if s.text.strip()]
    return "\n\n".join(blocks)


def build_default_speaker_map(segments: list) -> dict:
    """Create default speaker map: SPEAKER_00 -> Speaker 1, etc."""
    unique_speakers = []
    seen = set()
    for s in segments:
        if s.speaker not in seen:
            seen.add(s.speaker)
            unique_speakers.append(s.speaker)
    return {sp: f"Speaker {i + 1}" for i, sp in enumerate(unique_speakers)}


# ---------------------------------------------------------------------------
# Meeting detection
# ---------------------------------------------------------------------------

MEETING_FILENAME_PREFIXES = ("gmt", "zoom", "teams", "recording", "meet")


def is_meeting_filename(filename: str) -> bool:
    """Return True if filename matches known meeting recording patterns (case-insensitive)."""
    name = Path(filename).stem.lower()
    return any(name.startswith(prefix) for prefix in MEETING_FILENAME_PREFIXES)


def is_meeting_by_diarization(speakers: list) -> bool:
    """Return True if 2 or more unique speaker labels were detected."""
    return len(set(speakers)) >= 2


def extract_recording_date(filename: str) -> str:
    """
    Extract date from filename patterns like GMT20260331 -> 2026-03-31.
    Falls back to today's date.
    """
    import re
    stem = Path(filename).stem
    match = re.search(r"(\d{4})(\d{2})(\d{2})", stem)
    if match:
        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
    return datetime.now().strftime("%Y-%m-%d")


def extract_keywords(filename: str) -> list:
    """Extract meaningful tokens from filename for Obsidian search."""
    import re
    stem = Path(filename).stem
    tokens = re.split(r"[_\-\s]+", stem)
    return [t for t in tokens if t and len(t) > 2]


def detect_meeting(filename: str, speakers: list) -> MeetingDetectionResult:
    """
    Determine if the recording is a meeting based on filename and/or diarization.
    """
    by_filename = is_meeting_filename(filename)
    by_diarization = is_meeting_by_diarization(speakers)

    if by_filename and by_diarization:
        reason = "both"
    elif by_filename:
        reason = "filename_pattern"
    elif by_diarization:
        reason = "diarization_speakers"
    else:
        reason = "none"

    return MeetingDetectionResult(
        is_meeting=by_filename or by_diarization,
        detection_reason=reason,
        recording_date=extract_recording_date(filename),
        keywords=extract_keywords(filename),
    )


# ---------------------------------------------------------------------------
# Filename pre-population helper
# ---------------------------------------------------------------------------

def build_note_filename(audio_filename: str, date_str: str = None) -> str:
    """
    Build the pre-populated note filename: '{basename_without_extension} {YYYY-MM-DD}'
    """
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    stem = Path(audio_filename).stem
    return f"{stem} {date_str}"


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Transcribe an audio file with optional speaker diarization."
    )
    parser.add_argument("--file", required=True, help="Path to the audio file to transcribe")
    parser.add_argument(
        "--diarize",
        action="store_true",
        default=True,
        help="Enable speaker diarization (default: enabled)",
    )
    parser.add_argument(
        "--no-diarize",
        dest="diarize",
        action="store_false",
        help="Disable speaker diarization",
    )
    parser.add_argument(
        "--num-speakers",
        type=int,
        default=None,
        help="Hint for number of speakers (optional; auto-detected if omitted)",
    )
    args = parser.parse_args()

    audio_path = args.file
    diarize_enabled = args.diarize
    num_speakers = args.num_speakers

    if not Path(audio_path).exists():
        print(json.dumps({"success": False, "error": f"File not found: {audio_path}"}))
        sys.exit(1)

    format_error = validate_format(audio_path)
    if format_error:
        print(json.dumps({"success": False, "error": format_error, "stage": "validating"}))
        sys.exit(1)

    session_id = uuid.uuid4().hex[:12]

    # Stage 1: Transcribe (yap works directly on .m4a; WAV conversion only needed for pyannote)
    emit_progress("converting", "Preparing audio...", 10)
    emit_progress("transcribing", "Transcribing audio...", 40)
    transcribe_result = transcribe_audio(audio_path)
    if not transcribe_result["success"]:
        print(json.dumps(transcribe_result))
        _cleanup_temp_files()
        sys.exit(1)

    whisper_segments = transcribe_result.get("segments", [])  # empty for yap
    full_text = transcribe_result.get("text", "")
    transcription_provider = transcribe_result.get("provider", "unknown")

    duration_seconds = 0
    if whisper_segments:
        duration_seconds = int(whisper_segments[-1].get("end", 0))

    # Stage 2: Diarize (optional) — requires WAV conversion for pyannote
    diar_segments = []
    speaker_map = {}
    speakers_list = []

    if diarize_enabled:
        emit_progress("diarizing", "Identifying speakers...", 75)

        # Convert to WAV for pyannote (if not already done)
        ext = Path(audio_path).suffix.lower()
        if ext == ".wav":
            wav_path = audio_path
            is_temp_wav = False
        else:
            conv_result = convert_to_wav(audio_path, session_id)
            if conv_result["success"]:
                wav_path = conv_result["wav_path"]
                is_temp_wav = True
            else:
                # Can't diarize without WAV — fall back to plain text
                wav_path = None
                is_temp_wav = False

        if wav_path:
            diar_result = diarize(wav_path, num_speakers=num_speakers)
            if diar_result["success"]:
                raw_segments = diar_result["segments"]
                emit_progress("aligning", "Aligning transcript...", 90)
                # If we have Whisper segments with timestamps, use them for alignment
                # If we only have yap plain text, distribute text across diarization segments proportionally
                if whisper_segments:
                    aligned = align_whisper_to_diarization(whisper_segments, raw_segments)
                else:
                    aligned = _distribute_text_to_segments(full_text, raw_segments)
                diar_segments = merge_short_segments(aligned)
                speaker_map = build_default_speaker_map(diar_segments)
                speakers_list = list(speaker_map.values())
                raw_transcript = build_raw_transcript(diar_segments, speaker_map)
            else:
                # Diarization failed — fall back gracefully
                raw_transcript = full_text
        else:
            raw_transcript = full_text
    else:
        emit_progress("aligning", "Finalizing transcript...", 90)
        raw_transcript = full_text
        is_temp_wav = False

    # Meeting detection
    meeting = detect_meeting(Path(audio_path).name, speakers_list)

    # Build segments output
    segments_out = []
    for seg in diar_segments:
        segments_out.append(
            {
                "speaker": speaker_map.get(seg.speaker, seg.speaker),
                "start": seg.start,
                "end": seg.end,
                "text": seg.text,
            }
        )

    result = {
        "success": True,
        "rawTranscript": raw_transcript,
        "speakers": speakers_list,
        "segments": segments_out,
        "provider": f"{transcription_provider}+pyannote" if (diarize_enabled and diar_segments) else transcription_provider,
        "durationSeconds": duration_seconds,
        "tempFilePath": wav_path if is_temp_wav else "",
        "meetingDetection": {
            "isMeeting": meeting.is_meeting,
            "detectionReason": meeting.detection_reason,
            "recordingDate": meeting.recording_date,
            "keywords": meeting.keywords,
        },
    }

    print(json.dumps(result))
    _cleanup_temp_files()


if __name__ == "__main__":
    main()
