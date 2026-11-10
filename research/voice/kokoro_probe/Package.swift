// swift-tools-version: 6.0
// Mac prototype: Kokoro (FluidAudio, Core ML) speaking a narration sentence by sentence.
import PackageDescription

let package = Package(
    name: "KokoroProbe",
    platforms: [.macOS(.v15)],
    dependencies: [
        .package(url: "https://github.com/FluidInference/FluidAudio.git", exact: "0.18.3"),
    ],
    targets: [
        .executableTarget(name: "KokoroProbe", dependencies: [.product(name: "FluidAudio", package: "FluidAudio")]),
    ]
)
