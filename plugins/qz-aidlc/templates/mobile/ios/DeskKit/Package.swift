// swift-tools-version:6.0
// The client of the desk's HTTP interface and the screen's state, in Swift with no Apple-only framework, so its tests
// run with `swift test` on Linux as well as on a Mac. DeskKitTesting is the fake desk the tests and UI tests share.
import PackageDescription

let package = Package(
    name: "DeskKit",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "DeskKit", targets: ["DeskKit"]),
        .library(name: "DeskKitTesting", targets: ["DeskKitTesting"]),
    ],
    targets: [
        .target(name: "DeskKit"),
        .target(name: "DeskKitTesting", dependencies: ["DeskKit"]),
        .testTarget(name: "DeskKitTests", dependencies: ["DeskKit", "DeskKitTesting"]),
    ]
)
