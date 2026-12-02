// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "PersonaStudio",
    platforms: [.macOS(.v13)],
    dependencies: [.package(name: "ThoughtCore", path: "..")],
    targets: [
        .executableTarget(
            name: "PersonaStudio",
            dependencies: [.product(name: "ThoughtCore", package: "ThoughtCore")],
            swiftSettings: [.swiftLanguageMode(.v5)]
        ),
        .testTarget(name: "PersonaStudioTests", dependencies: ["PersonaStudio"])
    ]
)
