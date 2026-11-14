#!/bin/sh
# Compiles the app's identification and museum-pack sources together with the harness into a Mac
# command-line tool, bin/app_harness. Only Foundation, Core ML and Vision code: nothing that needs
# UIKit or SwiftUI.
#
#   research/identification/app_harness/build.sh                 build it
#   research/identification/app_harness/build.sh --list-sources  print the files it compiles
#                                                                (tools/packs/build_pack.py rebuilds the
#                                                                tool when one of them is newer)
set -e
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
APP="$ROOT/MuseumCompanion"
MODE="$1"
set -- \
  "$APP/Catalog/Artwork.swift" \
  "$APP/Catalog/ArtworkCatalog.swift" \
  "$APP/Museums/PackFormat.swift" \
  "$APP/Museums/CloudCatalog.swift" \
  "$APP/Museums/MuseumPack.swift" \
  "$APP/Museums/MuseumPackLoader.swift" \
  "$APP/Camera/Frame.swift" \
  "$APP/Identification/ArtworkIdentifier.swift" \
  "$APP/Identification/EmbeddingIndex.swift" \
  "$APP/Identification/PaintingCropper.swift" \
  "$APP/Identification/CoreMLEmbeddingIdentifier.swift" \
  "$ROOT/research/identification/app_harness/main.swift"
if [ "$MODE" = "--list-sources" ]; then
  printf '%s\n' "$@"
  exit 0
fi
mkdir -p "$ROOT/research/identification/bin"
swiftc -parse-as-library -swift-version 6 -O "$@" -o "$ROOT/research/identification/bin/app_harness"
echo "built research/identification/bin/app_harness"
