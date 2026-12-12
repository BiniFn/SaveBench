// swift-tools-version: 5.9
import PackageDescription
let package = Package(name: "GarlicCore", platforms: [.iOS(.v17), .macOS(.v14)], products: [.library(name: "GarlicCore", targets: ["GarlicCore"])], targets: [.systemLibrary(name: "CZlib"), .target(name: "GarlicCore", dependencies: ["CZlib"]), .testTarget(name: "GarlicCoreTests", dependencies: ["GarlicCore"])])
