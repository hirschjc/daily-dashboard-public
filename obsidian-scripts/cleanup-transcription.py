#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cleanup Transcription - Cleans up raw voice transcription using local NLP.
Falls back to Claude API if ANTHROPIC_API_KEY is set.
Called by main.js with: python3 cleanup-transcription.py "<raw_text>" <intensity> [--diarized]
Returns JSON to stdout.
"""

import sys
import os
import json
import re


# ---------------------------------------------------------------------------
# Local cleanup (no API needed)
# ---------------------------------------------------------------------------

FILLER_WORDS = re.compile(
    r'\b(um+|uh+|like|you know|i mean|basically|literally|actually|so|well|right|okay|ok|'
    r'kind of|sort of|you see|i guess|i think|i feel like|just|anyway|anyways)\b,?\s*',
    re.IGNORECASE
)

def local_cleanup(raw_text: str, intensity: str = "standard", diarized: bool = False) -> dict:
    """
    Clean up transcription text locally without any API.
    - minimal: fix obvious punctuation only
    - standard: remove filler words, fix punctuation, split into paragraphs
    - aggressive: standard + collapse repeated words, tighten sentences
    """
    text = raw_text.strip()
    if not text:
        return {"success": False, "error": "Empty transcription text"}

    if diarized:
        # Process each speaker block independently
        blocks = re.split(r'(\*\*[^\*]+\s\[\d{2}:\d{2}:\d{2}\]\*\*)', text)
        result_parts = []
        i = 0
        while i < len(blocks):
            if re.match(r'\*\*[^\*]+\s\[\d{2}:\d{2}:\d{2}\]\*\*', blocks[i]):
                header = blocks[i]
                body = blocks[i + 1] if i + 1 < len(blocks) else ""
                cleaned_body = _clean_block(body, intensity)
                result_parts.append(f"{header}\n{cleaned_body}")
                i += 2
            else:
                if blocks[i].strip():
                    result_parts.append(_clean_block(blocks[i], intensity))
                i += 1
        cleaned = "\n\n".join(p for p in result_parts if p.strip())
    else:
        cleaned = _clean_block(text, intensity)

    return {"success": True, "cleanedText": cleaned}


def _clean_block(text: str, intensity: str) -> str:
    text = text.strip()
    if not text:
        return text

    if intensity == "minimal":
        # Just fix spacing and basic punctuation
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'\s([,\.!?])', r'\1', text)
        return text.strip()

    # standard + aggressive: remove filler words
    text = FILLER_WORDS.sub(' ', text)

    # Collapse repeated words (e.g. "the the")
    text = re.sub(r'\b(\w+)\s+\1\b', r'\1', text, flags=re.IGNORECASE)

    # Fix spacing
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\s([,\.!?])', r'\1', text)

    # Capitalize after sentence-ending punctuation
    text = re.sub(r'([.!?])\s+([a-z])', lambda m: m.group(1) + ' ' + m.group(2).upper(), text)

    # Ensure first letter is capitalized
    if text:
        text = text[0].upper() + text[1:]

    if intensity == "aggressive":
        # Split into sentences and group into paragraphs (~3-4 sentences each)
        sentences = re.split(r'(?<=[.!?])\s+', text)
        paragraphs = []
        chunk = []
        for s in sentences:
            chunk.append(s)
            if len(chunk) >= 3:
                paragraphs.append(' '.join(chunk))
                chunk = []
        if chunk:
            paragraphs.append(' '.join(chunk))
        text = '\n\n'.join(paragraphs)
    else:
        # standard: split into paragraphs at natural breaks (sentence end + new thought)
        text = re.sub(r'([.!?])\s+([A-Z])', r'\1\n\n\2', text)

    return text.strip()


# ---------------------------------------------------------------------------
# Claude API cleanup (optional, used if ANTHROPIC_API_KEY is set)
# ---------------------------------------------------------------------------

INTENSITY_INSTRUCTIONS = {
    "minimal": "Fix only obvious grammar errors and add basic punctuation. Preserve filler words and natural speech patterns. Use a blank line between paragraphs.",
    "standard": "Fix grammar, add punctuation, remove filler words (um, uh, like), and break into logical paragraphs. Use a blank line (double newline) between each paragraph.",
    "aggressive": "Fix grammar, remove all filler words, restructure for maximum clarity and readability, and organize into well-formed paragraphs with clear topic flow. Use a blank line (double newline) between each paragraph.",
}

DIARIZED_INTENSITY_INSTRUCTIONS = {
    "minimal": "Fix only obvious grammar errors and add basic punctuation within each speaker block. Preserve filler words and natural speech patterns.",
    "standard": "Fix grammar, add punctuation, and remove filler words (um, uh, like) within each speaker block.",
    "aggressive": "Fix grammar, remove all filler words, and restructure for maximum clarity within each speaker block.",
}


def cleanup_with_claude(raw_text: str, intensity: str = "standard", diarized: bool = False) -> dict:
    try:
        import anthropic

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return {"success": False, "error": "ANTHROPIC_API_KEY not set"}

        if diarized:
            instruction = DIARIZED_INTENSITY_INSTRUCTIONS.get(intensity, DIARIZED_INTENSITY_INSTRUCTIONS["standard"])
            prompt = f"""You are cleaning up a diarized meeting transcript. The transcript is organized into speaker blocks, each starting with a header like **SpeakerName [HH:MM:SS]**.

Your task:
1. Preserve EVERY speaker header exactly as-is — the format **Name [HH:MM:SS]** must not be changed.
2. {instruction}
3. Do NOT merge blocks from different speakers.
4. Do NOT add information that wasn't spoken.
5. Output only the cleaned transcript, nothing else.

Diarized transcript:
{raw_text}"""
        else:
            instruction = INTENSITY_INSTRUCTIONS.get(intensity, INTENSITY_INSTRUCTIONS["standard"])
            prompt = f"""You are cleaning up a voice transcription. Your task:
1. {instruction}
2. Preserve the speaker's voice and intent — do not add information that wasn't spoken.
3. Output only the cleaned transcription text, nothing else.

Raw transcription:
{raw_text}"""

        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        cleaned = message.content[0].text.strip()
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        if not diarized:
            cleaned = re.sub(r'([.!?])\n([A-Z])', r'\1\n\n\2', cleaned)
        return {"success": True, "cleanedText": cleaned}

    except ImportError:
        return {"success": False, "error": "anthropic package not installed"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"success": False, "error": "Usage: cleanup-transcription.py <raw_text> [intensity] [--diarized]"}))
        sys.exit(1)

    raw_text = sys.argv[1]
    intensity = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else "standard"
    diarized = "--diarized" in sys.argv

    if not raw_text.strip():
        print(json.dumps({"success": False, "error": "Empty transcription text"}))
        sys.exit(1)

    # Use Claude if API key is available, otherwise fall back to local cleanup
    if os.environ.get("ANTHROPIC_API_KEY"):
        result = cleanup_with_claude(raw_text, intensity, diarized=diarized)
    else:
        result = local_cleanup(raw_text, intensity, diarized=diarized)

    print(json.dumps(result))


if __name__ == "__main__":
    main()
