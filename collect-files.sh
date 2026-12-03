#!/usr/bin/env bash

set -u

PROJECT_ROOT="$(pwd)"
DEST="$(mktemp -d /tmp/music-samples-files.XXXXXX)"

echo "Collecting files into: $DEST"

while IFS= read -r line; do
    path="$(printf '%s\n' "$line" \
        | sed -E 's/^[[:space:]]*([0-9]+\.[[:space:]]*|[-*][[:space:]]*)//' \
        | sed -E 's/^[[:space:]`]+//; s/[[:space:]`]+$//')"

    [ -z "$path" ] && continue

    src="$PROJECT_ROOT/$path"

    if [ -f "$src" ]; then
        filename="$(basename "$path")"

        if [ -e "$DEST/$filename" ]; then
            echo "DUPLICATE NAME - skipped: $path"
        else
            cp "$src" "$DEST/$filename"
            echo "Copied: $path -> $filename"
        fi
    else
        echo "Not found: $path"
    fi
done

echo
echo "Files collected in:"
echo "$DEST"

open "$DEST"