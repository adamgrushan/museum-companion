#!/bin/sh
# Compiles the app's identification sources together with the harness into a Mac command-line tool.
set -e
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
APP="$ROOT/MuseumCompanion"
mkdir -p "$ROOT/research/identification/bin"
swiftc -parse-as-library -swift-version 6 -O \
  "$APP/Catalog/Artwork.swift" \
  "$APP/Catalog/ArtworkCatalog.swift" \
  "$APP/Camera/Frame.swift" \
  "$APP/Identification/ArtworkIdentifier.swift" \
  "$APP/Identification/EmbeddingIndex.swift" \
  "$APP/Identification/PaintingCropper.swift" \
  "$APP/Identification/CoreMLEmbeddingIdentifier.swift" \
  "$ROOT/research/identification/app_harness/main.swift" \
  -o "$ROOT/research/identification/bin/app_harness"
echo "built research/identification/bin/app_harness"
