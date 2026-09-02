#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Transcribe Audio - Converts audio file to text.

Priority order:
  1. Yap  - on-device, macOS 26+, no API key needed (brew install finnvoor/tap/yap)
  2. Claude API - cloud fallback, requires ANTHROPIC_API_KEY
  3. AWS Transcribe - legacy fallback, requires boto3 + S3 bucket config

Called by main.js IPC handler: python3 transcribe-audio.py <audio_file_path>
Returns JSON to stdout: { success, text, provider } or { success: false, error }
"""

import sys
import os
import json
import subprocess
import shutil
import tempfile
from pathlib import Path


# ---------------------------------------------------------------------------
# 1. Yap (on-device, macOS 26+, Speech.framework)
# ---------------------------------------------------------------------------

def convert_to_m4a(audio_file_path: str):
    """Convert audio to m4a using ffmpeg if needed. Returns (path, is_temp)."""
    path = Path(audio_file_path)
    if path.suffix.lower() in ('.m4a', '.mp3', '.wav', '.aiff', '.caf'):
        return audio_file_path, False  # already supported

    ffmpeg_path = (
        shutil.which("ffmpeg")
        or (os.path.isfile("/opt/homebrew/bin/ffmpeg") and "/opt/homebrew/bin/ffmpeg")
        or (os.path.isfile("/usr/local/bin/ffmpeg") and "/usr/local/bin/ffmpeg")
        or None
    )
    if not ffmpeg_path:
        return None, False

    tmp = tempfile.NamedTemporaryFile(suffix='.m4a', delete=False)
    tmp.close()
    try:
        result = subprocess.run(
            [ffmpeg_path, '-y', '-i', audio_file_path,
             '-ac', '1', '-ar', '16000', '-c:a', 'aac', '-b:a', '64k', tmp.name],
            capture_output=True, timeout=300
        )
        if result.returncode == 0:
            return tmp.name, True
    except Exception:
        pass
    Path(tmp.name).unlink(missing_ok=True)
    return None, False


def transcribe_with_yap(audio_file_path: str) -> dict:
    """
    Transcribe using Yap CLI (https://github.com/finnvoor/yap).
    Requires: yap in PATH (macOS 26+), ffmpeg for webm/non-native format conversion.
    Completely on-device — no API keys, no network, no cost.
    """
    # Ensure Homebrew paths are in PATH for subprocess
    os.environ['PATH'] = f"/usr/local/bin:/opt/homebrew/bin:{os.environ.get('PATH', '')}"
    
    # shutil.which may fail in Electron's stripped PATH — fall back to known locations
    yap_path = (
        shutil.which("yap")
        or (os.path.isfile("/usr/local/bin/yap") and "/usr/local/bin/yap")
        or (os.path.isfile("/opt/homebrew/bin/yap") and "/opt/homebrew/bin/yap")
        or None
    )
    if not yap_path:
        return {"success": False, "error": f"yap not found in PATH. PATH={os.environ.get('PATH')}"}

    # Convert to m4a if needed (yap only supports AVFoundation formats)
    converted_path, is_temp = convert_to_m4a(audio_file_path)
    if converted_path is None:
        return {"success": False, "error": "ffmpeg not found — needed to convert webm to m4a (brew install ffmpeg)"}

    try:
        result = subprocess.run(
            [yap_path, "transcribe", "--txt", converted_path],
            capture_output=True,
            text=True,
            timeout=1200,
        )

        if result.returncode != 0:
            err = result.stderr.strip() or f"yap exited with code {result.returncode}"
            return {"success": False, "error": f"yap error: {err}"}

        text = result.stdout.strip()
        if not text:
            return {"success": False, "error": "yap returned empty transcription"}

        return {"success": True, "text": text, "provider": "yap"}

    except subprocess.TimeoutExpired:
        return {"success": False, "error": "yap timed out after 120s"}
    except Exception as e:
        return {"success": False, "error": f"yap exception: {e}"}
    finally:
        if is_temp:
            Path(converted_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 2. OpenAI Whisper API fallback
# ---------------------------------------------------------------------------

def transcribe_with_openai(audio_file_path: str) -> dict:
    """Fallback: OpenAI Whisper API transcription."""
    try:
        import openai
        
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            return {"success": False, "error": "OPENAI_API_KEY not set"}
        
        client = openai.OpenAI(api_key=api_key)
        
        with open(audio_file_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file
            )
        
        return {"success": True, "text": transcript.text, "provider": "openai-whisper"}
        
    except ImportError:
        return {"success": False, "error": "openai package not installed"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ---------------------------------------------------------------------------
# 3. Claude API fallback
# ---------------------------------------------------------------------------

def transcribe_with_claude(audio_file_path: str) -> dict:
    """Fallback: send audio to Claude as base64 and ask for transcription."""
    try:
        import anthropic
        import base64

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return {"success": False, "error": "ANTHROPIC_API_KEY not set"}

        with open(audio_file_path, "rb") as f:
            audio_b64 = base64.b64encode(f.read()).decode("utf-8")

        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=4096,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Please transcribe the following audio recording verbatim. "
                                "Output only the transcription text, nothing else."
                            ),
                        },
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "audio/webm",
                                "data": audio_b64,
                            },
                        },
                    ],
                }
            ],
        )
        text = message.content[0].text.strip()
        return {"success": True, "text": text, "provider": "claude"}

    except ImportError:
        return {"success": False, "error": "anthropic package not installed"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ---------------------------------------------------------------------------
# 3. AWS Transcribe (legacy, kept for completeness)
# ---------------------------------------------------------------------------

def transcribe_with_aws(audio_file_path: str) -> dict:
    """Legacy: AWS Transcribe via S3. Requires boto3 + VOICE_TRANSCRIBE_S3_BUCKET."""
    try:
        import boto3
        import time
        import uuid
        import urllib.request

        bucket = os.environ.get("VOICE_TRANSCRIBE_S3_BUCKET")
        region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")

        if not bucket:
            return {"success": False, "error": "VOICE_TRANSCRIBE_S3_BUCKET not set"}

        s3 = boto3.client("s3", region_name=region)
        transcribe = boto3.client("transcribe", region_name=region)

        s3_key = f"voice-transcribe-temp/{uuid.uuid4()}.webm"
        s3.upload_file(audio_file_path, bucket, s3_key)

        job_name = f"voice-note-{uuid.uuid4().hex[:12]}"
        transcribe.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": f"s3://{bucket}/{s3_key}"},
            MediaFormat="webm",
            LanguageCode="en-US",
        )

        for _ in range(45):
            time.sleep(2)
            resp = transcribe.get_transcription_job(TranscriptionJobName=job_name)
            status = resp["TranscriptionJob"]["TranscriptionJobStatus"]
            if status == "COMPLETED":
                uri = resp["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]
                with urllib.request.urlopen(uri) as r:
                    data = json.loads(r.read())
                text = data["results"]["transcripts"][0]["transcript"]
                s3.delete_object(Bucket=bucket, Key=s3_key)
                transcribe.delete_transcription_job(TranscriptionJobName=job_name)
                return {"success": True, "text": text, "provider": "aws"}
            elif status == "FAILED":
                s3.delete_object(Bucket=bucket, Key=s3_key)
                return {"success": False, "error": "AWS Transcribe job failed"}

        return {"success": False, "error": "AWS Transcribe timed out"}

    except ImportError:
        return {"success": False, "error": "boto3 not installed"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) < 2:
        print(json.dumps({"success": False, "error": "Usage: transcribe-audio.py <audio_file_path>"}))
        sys.exit(1)

    audio_path = sys.argv[1]
    if not Path(audio_path).exists():
        print(json.dumps({"success": False, "error": f"File not found: {audio_path}"}))
        sys.exit(1)

    # Try Yap first (on-device, macOS 26+)
    result = transcribe_with_yap(audio_path)

    # Fall back to OpenAI Whisper if Yap unavailable or failed
    if not result["success"]:
        print(f"Yap failed ({result.get('error')}), trying OpenAI Whisper...", file=sys.stderr)
        result = transcribe_with_openai(audio_path)

    # Fall back to Claude if OpenAI unavailable
    if not result["success"]:
        print(f"OpenAI failed ({result.get('error')}), trying Claude...", file=sys.stderr)
        result = transcribe_with_claude(audio_path)

    # Last resort: AWS Transcribe (only if S3 bucket configured)
    if not result["success"] and os.environ.get("VOICE_TRANSCRIBE_S3_BUCKET"):
        print(f"Claude failed ({result.get('error')}), trying AWS...", file=sys.stderr)
        result = transcribe_with_aws(audio_path)

    print(json.dumps(result))


if __name__ == "__main__":
    main()
