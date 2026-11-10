#!/bin/sh
# Compiles the app's narration sources with the probe into a Mac command-line tool.
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP="$ROOT/MuseumCompanion"
mkdir -p "$ROOT/research/narration/bin"
swiftc -parse-as-library -swift-version 6 -O \
  "$APP/Catalog/Artwork.swift" \
  "$APP/Narration/ArtworkInfoGatherer.swift" \
  "$APP/Narration/NarrationWriter.swift" \
  "$APP/Narration/Storyteller.swift" \
  "$ROOT/research/narration/main.swift" \
  -o "$ROOT/research/narration/bin/narration_probe"
echo "built research/narration/bin/narration_probe"
