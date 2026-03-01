#!/usr/bin/env python3
"""Parse the last messages from the transcript JSONL file"""
import json
import sys

transcript_path = r"C:\Users\p\.claude\projects\c--Users-p-Downloads-text-2-sql-openanalyst-main\b55b004d-9e6d-4c23-8e96-79bcd5734587.jsonl"

messages = []

# Read last 500KB of file
with open(transcript_path, 'r', encoding='utf-8', errors='ignore') as f:
    # Seek to end
    f.seek(0, 2)
    size = f.tell()
    # Go back 500KB from end
    start_pos = max(0, size - 500000)
    f.seek(start_pos)
    # Skip partial line
    if start_pos > 0:
        f.readline()

    # Read and parse lines
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)

            # Look for user messages
            if obj.get('type') == 'user':
                msg = obj.get('message', {})
                if isinstance(msg, str):
                    messages.append(('user', msg))
                elif isinstance(msg, dict):
                    text = msg.get('text', '')
                    if text:
                        messages.append(('user', text))

            # Look for assistant text messages
            elif obj.get('type') == 'assistant':
                msg = obj.get('message', {})
                if isinstance(msg, dict):
                    content = msg.get('content', [])
                    if isinstance(content, list):
                        for c in content:
                            if isinstance(c, dict) and c.get('type') == 'text':
                                text = c.get('text', '')
                                if text and len(text) > 10:  # Skip very short messages
                                    messages.append(('assistant', text[:1000]))  # Truncate long messages
        except Exception as e:
            # Skip lines that can't be parsed
            pass

# Print last 5 messages
print("=" * 80)
print("LAST 5 MESSAGES FROM TRANSCRIPT")
print("=" * 80)
for role, msg in messages[-5:]:
    print(f"\n{'='*80}")
    print(f"{role.upper()}:")
    print(f"{'='*80}")
    print(msg[:500])  # First 500 chars
    if len(msg) > 500:
        print("... (truncated)")
