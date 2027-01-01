// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "DreamCoStarter",
    targets: [
        .executableTarget(
            name: "Starter",
            path: "Sources/Starter",
            swiftSettings: [.unsafeFlags(["-Ounchecked"])]
        )
    ]
)
