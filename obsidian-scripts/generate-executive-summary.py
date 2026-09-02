#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate Executive Summary - Creates a 3-5 bullet point summary of a meeting transcript.
Called by main.js: python3 generate-executive-summary.py "<cleaned_transcript>" "<meeting_title_hint>"
Returns JSON: { success: true, summary: "- bullet\n- bullet\n..." } or { success: false, error: "..." }
"""

import sys
import os
import json


def generate_summary(cleaned_transcript: str, meeting_title_hint: str = "") -> dict:
    try:
        import anthropic

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return {"success": False, "error": "ANTHROPIC_API_KEY not set"}

        title_context = f' titled "{meeting_title_hint}"' if meeting_title_hint else ""
        prompt = f"""Summarize this meeting transcript{title_context} in 3-5 bullet points covering key decisions, action items, and topics discussed. Output only the bullet list, nothing else. Use markdown bullet format (- bullet text).

Transcript:
{cleaned_transcript}"""

        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        summary = message.content[0].text.strip()
        return {"success": True, "summary": summary}

    except ImportError:
        return {"success": False, "error": "anthropic package not installed"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"success": False, "error": "Usage: generate-executive-summary.py <cleaned_transcript> [meeting_title_hint]"}))
        sys.exit(1)

    cleaned_transcript = sys.argv[1]
    meeting_title_hint = sys.argv[2] if len(sys.argv) > 2 else ""

    if not cleaned_transcript.strip():
        print(json.dumps({"success": False, "error": "Empty transcript"}))
        sys.exit(1)

    result = generate_summary(cleaned_transcript, meeting_title_hint)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
