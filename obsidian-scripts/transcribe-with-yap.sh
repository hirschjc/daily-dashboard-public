#!/bin/bash
# Wrapper script to call yap with proper PATH
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"

AUDIO_FILE="$1"

# Debug logging
echo "[Shell Script] Called with: $AUDIO_FILE" >> /tmp/yap-debug.log
echo "[Shell Script] PATH: $PATH" >> /tmp/yap-debug.log

if [ -z "$AUDIO_FILE" ]; then
    echo '{"success": false, "error": "No audio file provided"}'
    exit 1
fi

# Convert to m4a if needed
if [[ "$AUDIO_FILE" == *.webm ]]; then
    M4A_FILE="${AUDIO_FILE%.webm}.m4a"
    ffmpeg -y -i "$AUDIO_FILE" -c:a aac "$M4A_FILE" >/dev/null 2>&1
    if [ $? -ne 0 ]; then
        echo '{"success": false, "error": "ffmpeg conversion failed"}'
        exit 1
    fi
    AUDIO_FILE="$M4A_FILE"
fi

# Call yap
TEXT=$(yap transcribe --txt "$AUDIO_FILE" 2>&1)
EXIT_CODE=$?

# Clean up m4a if we created it
if [[ "$AUDIO_FILE" == *.m4a ]]; then
    rm -f "$AUDIO_FILE"
fi

if [ $EXIT_CODE -eq 0 ]; then
    # Escape quotes in text for JSON
    TEXT_ESCAPED=$(echo "$TEXT" | sed 's/"/\\"/g' | tr '\n' ' ')
    echo "{\"success\": true, \"text\": \"$TEXT_ESCAPED\", \"provider\": \"yap-shell\"}"
else
    ERROR_ESCAPED=$(echo "$TEXT" | sed 's/"/\\"/g' | tr '\n' ' ')
    echo "{\"success\": false, \"error\": \"$ERROR_ESCAPED\"}"
fi
