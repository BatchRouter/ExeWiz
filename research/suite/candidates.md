# EWZ installer candidates

Snapshot of [CoreWiz 37ea03d](https://github.com/BatchRouter/CoreWiz/blob/37ea03d0347c4dba09492c3eef85ff4c130f0d76/docs/ewz-candidates.md) on 21 December 2026. Links point to local copies where available. Run commands from CoreWiz.

21 December 2026 · [Published assets](published.md) · [Build and verify](packaging.md) · [Product audit](audit.md)

The local collection covers 136 releases across 20 projects. Only the three entries marked **Published setup** came from an existing setup attachment on the matching release. Those StartWiz files run a bootstrap program. ExeWiz checked all 18 target trees without executing the installers.

The other 133 packages are unsigned candidates. [Current builds](candidate-SHA256SUMS) cover 16 native releases. The [archive checksums](history-SHA256SUMS) cover 94 earlier native versions and 23 offline pages. Each row identifies the original tag. The [pinned inputs](history.tsv) list the exact archive name, byte length and digest. Early SearchWiz releases still identify themselves as FindWiz.

All six means Linux, macOS and Windows on both x64 and ARM64. Shorter lists reflect upstream availability. Web entries use the system browser. CoreWiz entries show library source and link to both original crates. StartWiz 0.1 entries are archived download catalogs. Their external links need a connection.

| Upstream | Channel | Package | Targets | Filename |
| --- | --- | --- | --- | --- |
| [ApiWiz v0.2.0](https://github.com/BatchRouter/ApiWiz/releases/tag/v0.2.0) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `ApiWiz-Setup.ewz` |
| [ApiWiz v0.1.4](https://github.com/BatchRouter/ApiWiz/releases/tag/v0.1.4) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `ApiWiz-Setup.ewz` |
| [ApiWiz v0.1.3](https://github.com/BatchRouter/ApiWiz/releases/tag/v0.1.3) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `ApiWiz-Setup.ewz` |
| [ApiWiz v0.1.2](https://github.com/BatchRouter/ApiWiz/releases/tag/v0.1.2) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `ApiWiz-Setup.ewz` |
| [ApiWiz v0.1.1](https://github.com/BatchRouter/ApiWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `ApiWiz-Setup.ewz` |
| [ApiWiz v0.1.0](https://github.com/BatchRouter/ApiWiz/releases/tag/v0.1.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `ApiWiz-Setup.ewz` |
| [BenchWiz v0.2.0](https://github.com/BatchRouter/BenchWiz/releases/tag/v0.2.0) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `BenchWiz-Setup.ewz` |
| [BenchWiz v0.1.1](https://github.com/BatchRouter/BenchWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `BenchWiz-Setup.ewz` |
| [BenchWiz v0.1.0](https://github.com/BatchRouter/BenchWiz/releases/tag/v0.1.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `BenchWiz-Setup.ewz` |
| [CopyWiz v0.5.0](https://github.com/BatchRouter/CopyWiz/releases/tag/v0.5.0) | Stable | Current build | All six | `CopyWiz-Setup.ewz` |
| [CopyWiz v0.4.1](https://github.com/BatchRouter/CopyWiz/releases/tag/v0.4.1) | Stable | Archive | All six | `CopyWiz-Setup.ewz` |
| [CopyWiz v0.4.0](https://github.com/BatchRouter/CopyWiz/releases/tag/v0.4.0) | Stable | Archive | All six | `CopyWiz-Setup.ewz` |
| [CopyWiz v0.3.0](https://github.com/BatchRouter/CopyWiz/releases/tag/v0.3.0) | Stable | Archive | All six | `CopyWiz-Setup.ewz` |
| [CopyWiz v0.2.1](https://github.com/BatchRouter/CopyWiz/releases/tag/v0.2.1) | Stable | Archive | linux-arm64, linux-x64, macos-arm64, macos-x64, windows-x64 | `CopyWiz-Setup.ewz` |
| [CopyWiz v0.2.0](https://github.com/BatchRouter/CopyWiz/releases/tag/v0.2.0) | Stable | Archive | linux-arm64, linux-x64, macos-arm64, macos-x64, windows-x64 | `CopyWiz-Setup.ewz` |
| [CoreWiz v0.3.0](https://github.com/BatchRouter/CoreWiz/releases/tag/v0.3.0) | Stable | Offline pages | web | `CoreWiz-Setup.ewz` |
| [CoreWiz v0.2.3](https://github.com/BatchRouter/CoreWiz/releases/tag/v0.2.3) | Stable | Offline pages | web | `CoreWiz-Setup.ewz` |
| [CoreWiz v0.2.2](https://github.com/BatchRouter/CoreWiz/releases/tag/v0.2.2) | Stable | Offline pages | web | `CoreWiz-Setup.ewz` |
| [CoreWiz v0.2.1](https://github.com/BatchRouter/CoreWiz/releases/tag/v0.2.1) | Stable | Offline pages | web | `CoreWiz-Setup.ewz` |
| [CoreWiz v0.2.0](https://github.com/BatchRouter/CoreWiz/releases/tag/v0.2.0) | Stable | Offline pages | web | `CoreWiz-Setup.ewz` |
| [CoreWiz v0.1.0](https://github.com/BatchRouter/CoreWiz/releases/tag/v0.1.0) | Stable | Offline pages | web | `CoreWiz-Setup.ewz` |
| [DesignWiz v0.6.0](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.6.0) | Stable | Offline pages | web | `DesignWiz-Setup.ewz` |
| [DesignWiz v0.5.1](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.5.1) | Stable | Offline pages | web | `DesignWiz-Setup.ewz` |
| [DesignWiz v0.5.0](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.5.0) | Stable | Offline pages | web | `DesignWiz-Setup.ewz` |
| [DesignWiz v0.4.0](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.4.0) | Stable | Offline pages | web | `DesignWiz-Setup.ewz` |
| [DesignWiz v0.3.1](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.3.1) | Stable | Offline pages | web | `DesignWiz-Setup.ewz` |
| [DesignWiz v0.3.0](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.3.0) | Stable | Offline pages | web | `DesignWiz-Setup.ewz` |
| [DesignWiz v0.2.0](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.2.0) | Stable | Offline pages | web | `DesignWiz-Setup.ewz` |
| [DiskWiz v0.2.0](https://github.com/BatchRouter/DiskWiz/releases/tag/v0.2.0) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `DiskWiz-Setup.ewz` |
| [DiskWiz v0.1.4](https://github.com/BatchRouter/DiskWiz/releases/tag/v0.1.4) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `DiskWiz-Setup.ewz` |
| [DiskWiz v0.1.3](https://github.com/BatchRouter/DiskWiz/releases/tag/v0.1.3) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `DiskWiz-Setup.ewz` |
| [DiskWiz v0.1.2](https://github.com/BatchRouter/DiskWiz/releases/tag/v0.1.2) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `DiskWiz-Setup.ewz` |
| [DiskWiz v0.1.1](https://github.com/BatchRouter/DiskWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `DiskWiz-Setup.ewz` |
| [DiskWiz v0.1.0](https://github.com/BatchRouter/DiskWiz/releases/tag/v0.1.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `DiskWiz-Setup.ewz` |
| [DocWiz v0.2.1](https://github.com/BatchRouter/DocWiz/releases/tag/v0.2.1) | Stable | Offline pages | web | `DocWiz-Setup.ewz` |
| [DocWiz v0.2.0](https://github.com/BatchRouter/DocWiz/releases/tag/v0.2.0) | Stable | Offline pages | web | `DocWiz-Setup.ewz` |
| [DocWiz v0.1.4](https://github.com/BatchRouter/DocWiz/releases/tag/v0.1.4) | Stable | Offline pages | web | `DocWiz-Setup.ewz` |
| [DocWiz v0.1.3](https://github.com/BatchRouter/DocWiz/releases/tag/v0.1.3) | Stable | Offline pages | web | `DocWiz-Setup.ewz` |
| [DocWiz v0.1.2](https://github.com/BatchRouter/DocWiz/releases/tag/v0.1.2) | Stable | Offline pages | web | `DocWiz-Setup.ewz` |
| [DocWiz v0.1.1](https://github.com/BatchRouter/DocWiz/releases/tag/v0.1.1) | Stable | Offline pages | web | `DocWiz-Setup.ewz` |
| [DocWiz v0.1.0](https://github.com/BatchRouter/DocWiz/releases/tag/v0.1.0) | Stable | Offline pages | web | `DocWiz-Setup.ewz` |
| [ExeWiz v0.5.1](https://github.com/BatchRouter/ExeWiz/releases/tag/v0.5.1) | Stable | Current build | All six | `ExeWiz-Setup.ewz` |
| [ExeWiz v0.5.0](https://github.com/BatchRouter/ExeWiz/releases/tag/v0.5.0) | Preview | Archive | All six | `ExeWiz-Setup.ewz` |
| [ExeWiz v0.4.1](https://github.com/BatchRouter/ExeWiz/releases/tag/v0.4.1) | Preview | Archive | All six | `ExeWiz-Setup.ewz` |
| [ExeWiz v0.4.0](https://github.com/BatchRouter/ExeWiz/releases/tag/v0.4.0) | Preview | Archive | linux-x64, windows-x64 | `ExeWiz-Setup.ewz` |
| [FileWiz v0.1.3](https://github.com/BatchRouter/FileWiz/releases/tag/v0.1.3) | Preview | Current build | windows-x64 | `FileWiz-Setup.ewz` |
| [FileWiz v0.1.2](https://github.com/BatchRouter/FileWiz/releases/tag/v0.1.2) | Preview | Archive | windows-x64 | `FileWiz-Setup.ewz` |
| [FileWiz v0.1.1](https://github.com/BatchRouter/FileWiz/releases/tag/v0.1.1) | Preview | Archive | windows-x64 | `FileWiz-Setup.ewz` |
| [FileWiz v0.1.0](https://github.com/BatchRouter/FileWiz/releases/tag/v0.1.0) | Preview | Archive | windows-x64 | `FileWiz-Setup.ewz` |
| [GrepWiz v0.2.0](https://github.com/BatchRouter/GrepWiz/releases/tag/v0.2.0) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `GrepWiz-Setup.ewz` |
| [GrepWiz v0.1.1](https://github.com/BatchRouter/GrepWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `GrepWiz-Setup.ewz` |
| [GrepWiz v0.1.0](https://github.com/BatchRouter/GrepWiz/releases/tag/v0.1.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `GrepWiz-Setup.ewz` |
| [HashWiz v0.2.0](https://github.com/BatchRouter/HashWiz/releases/tag/v0.2.0) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `HashWiz-Setup.ewz` |
| [HashWiz v0.1.1](https://github.com/BatchRouter/HashWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `HashWiz-Setup.ewz` |
| [HashWiz v0.1.0](https://github.com/BatchRouter/HashWiz/releases/tag/v0.1.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `HashWiz-Setup.ewz` |
| [KeyWiz v0.1.3](https://github.com/BatchRouter/KeyWiz/releases/tag/v0.1.3) | Preview | Current build | windows-x64 | `KeyWiz-Setup.ewz` |
| [KeyWiz v0.1.2](https://github.com/BatchRouter/KeyWiz/releases/tag/v0.1.2) | Preview | Archive | windows-x64 | `KeyWiz-Setup.ewz` |
| [KeyWiz v0.1.1](https://github.com/BatchRouter/KeyWiz/releases/tag/v0.1.1) | Preview | Archive | windows-x64 | `KeyWiz-Setup.ewz` |
| [KeyWiz v0.1.0](https://github.com/BatchRouter/KeyWiz/releases/tag/v0.1.0) | Preview | Archive | windows-x64 | `KeyWiz-Setup.ewz` |
| [McpWiz v0.3.0](https://github.com/BatchRouter/McpWiz/releases/tag/v0.3.0) | Stable | Current build | All six | `McpWiz-Setup.ewz` |
| [McpWiz v0.2.1](https://github.com/BatchRouter/McpWiz/releases/tag/v0.2.1) | Stable | Archive | All six | `McpWiz-Setup.ewz` |
| [McpWiz v0.2.0](https://github.com/BatchRouter/McpWiz/releases/tag/v0.2.0) | Stable | Archive | All six | `McpWiz-Setup.ewz` |
| [McpWiz v0.1.1](https://github.com/BatchRouter/McpWiz/releases/tag/v0.1.1) | Stable | Archive | All six | `McpWiz-Setup.ewz` |
| [McpWiz v0.1.0](https://github.com/BatchRouter/McpWiz/releases/tag/v0.1.0) | Stable | Archive | All six | `McpWiz-Setup.ewz` |
| [SearchWiz v0.4.4](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.4.4) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `SearchWiz-Setup.ewz` |
| [SearchWiz v0.4.3](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.4.3) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SearchWiz-Setup.ewz` |
| [SearchWiz v0.4.2](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.4.2) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SearchWiz-Setup.ewz` |
| [SearchWiz v0.4.1](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.4.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SearchWiz-Setup.ewz` |
| [SearchWiz v0.4.0](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.4.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SearchWiz-Setup.ewz` |
| [SearchWiz v0.3.1](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.3.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SearchWiz-Setup.ewz` |
| [SearchWiz v0.3.0](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.3.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SearchWiz-Setup.ewz` |
| [SearchWiz v0.2.2](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.2.2) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `FindWiz-Setup.ewz` |
| [SearchWiz v0.2.1](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.2.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `FindWiz-Setup.ewz` |
| [SearchWiz v0.2.0](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.2.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `FindWiz-Setup.ewz` |
| [SearchWiz v0.1.1](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `FindWiz-Setup.ewz` |
| [SearchWiz v0.1.0](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.1.0) | Stable | Archive | linux-x64, windows-x64 | `FindWiz-Setup.ewz` |
| [ShellWiz v0.1.13](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.13) | Preview | Current build | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.12](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.12) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.11](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.11) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.10](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.10) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.9](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.9) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.8](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.8) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.7](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.7) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.6](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.6) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.5](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.5) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.4](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.4) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.3](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.3) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.2](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.2) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.1](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.1) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [ShellWiz v0.1.0](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.0) | Preview | Archive | windows-x64 | `ShellWiz-Setup.ewz` |
| [SpaceWiz v0.6.4](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.6.4) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.6.3](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.6.3) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.6.2](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.6.2) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.6.1](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.6.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.6.0](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.6.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.5.0](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.5.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.4.1](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.4.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.4.0](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.4.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.3.4](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.3.4) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.3.3](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.3.3) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.3.2](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.3.2) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.3.1](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.3.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.3.0](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.3.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.2.0](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.2.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [SpaceWiz v0.1.1](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `SpaceWiz-Setup.ewz` |
| [StartWiz v0.2.14](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.14) | Stable | Published setup | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.13](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.13) | Stable | Published setup | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.11](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.11) | Stable | Published setup | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.10](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.10) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.9](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.9) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.8](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.8) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.7](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.7) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.6](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.6) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.5](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.5) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.4](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.4) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.3](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.3) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.2](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.2) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.1](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.1) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.2.0](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.0) | Stable | Archive | All six | `StartWiz-Setup.ewz` |
| [StartWiz v0.1.2](https://github.com/BatchRouter/StartWiz/releases/tag/v0.1.2) | Stable | Offline pages | web | `StartWiz-Setup.ewz` |
| [StartWiz v0.1.1](https://github.com/BatchRouter/StartWiz/releases/tag/v0.1.1) | Stable | Offline pages | web | `StartWiz-Setup.ewz` |
| [StartWiz v0.1.0](https://github.com/BatchRouter/StartWiz/releases/tag/v0.1.0) | Stable | Offline pages | web | `StartWiz-Setup.ewz` |
| [TaskWiz v0.1.0](https://github.com/BatchRouter/TaskWiz/releases/tag/v0.1.0) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `TaskWiz-Setup.ewz` |
| [WatchWiz v0.2.0](https://github.com/BatchRouter/WatchWiz/releases/tag/v0.2.0) | Stable | Current build | linux-x64, macos-arm64, macos-x64, windows-x64 | `WatchWiz-Setup.ewz` |
| [WatchWiz v0.1.1](https://github.com/BatchRouter/WatchWiz/releases/tag/v0.1.1) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `WatchWiz-Setup.ewz` |
| [WatchWiz v0.1.0](https://github.com/BatchRouter/WatchWiz/releases/tag/v0.1.0) | Stable | Archive | linux-x64, macos-arm64, macos-x64, windows-x64 | `WatchWiz-Setup.ewz` |
| [ZipWiz v0.3.7](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.7) | Stable | Current build | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.3.6](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.6) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.3.5](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.5) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.3.4](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.4) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.3.3](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.3) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.3.2](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.2) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.3.1](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.1) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.3.0](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.0) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.2.0](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.2.0) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
| [ZipWiz v0.1.0](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.1.0) | Stable | Archive | All six | `ZipWiz-Setup.ewz` |
