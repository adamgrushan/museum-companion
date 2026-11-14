#!/bin/sh
# Compiles the app's narration sources with the probe into a Mac command-line tool. The museum-pack
# files are there to read a pack folder (MuseumPack.load(from:)); they're Foundation only.
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP="$ROOT/MuseumCompanion"
mkdir -p "$ROOT/research/narration/bin"
swiftc -parse-as-library -swift-version 6 -O \
  "$APP/Catalog/Artwork.swift" \
  "$APP/Museums/PackFormat.swift" \
  "$APP/Museums/CloudCatalog.swift" \
  "$APP/Museums/MuseumPack.swift" \
  "$APP/Museums/MuseumPackLoader.swift" \
  "$APP/Narration/ArtworkInfoGatherer.swift" \
  "$APP/Narration/NarrationWriter.swift" \
  "$APP/Narration/Storyteller.swift" \
  "$ROOT/research/narration/main.swift" \
  -o "$ROOT/research/narration/bin/narration_probe"
echo "built research/narration/bin/narration_probe"
