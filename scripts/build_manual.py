"""Build the offline ExeWiz handbook and reject broken local documentation links."""

from base64 import b64encode
from html import escape
import json
from pathlib import Path
import argparse
import posixpath
import re
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    "README.md": ("start", "Getting started"),
    "TERMINAL.md": ("terminal", "Terminal tools"),
    "docs/build.md": ("builder", "Build projects"),
    "docs/doctor.md": ("doctor", "Diagnose compatibility"),
    "docs/portable.md": ("portable", "Lua and WebAssembly"),
    "sdk/conformance/README.md": ("tally", "SDK conformance tests"),
    "research/native/sum/README.md": ("sum-program", "Independent native programs in five languages"),
    "research/native/pnginfo/README.md": ("pnginfo", "Go source experiment"),
    "docs/sdk.md": ("sdk", "Application SDK"),
    "docs/engines.md": ("game", "Game engine exports"),
    "docs/distributed.md": ("distributed", "Distributed builds"),
    "docs/storage.md": ("storage", "Large games and shared files"),
    "docs/packaging.md": ("create", "Packaging apps"),
    "docs/compression.md": ("compression", "ZipWiz compression"),
    "docs/dotnet.md": ("dotnet", "Publishing C# apps"),
    "docs/updates.md": ("updates", "Signed updates"),
    "docs/troubleshooting.md": ("help", "Troubleshooting"),
    "docs/macos-testing.md": ("mac", "Testing on macOS"),
    "packaging/README.md": ("build", "Building ExeWiz"),
    "ARCHITECTURE.md": ("format", "Format and runtime"),
    "research/README.md": ("library", "Research library"),
    "research/reports/Compiler qualification and language support.md": ("compiler-study", "Compiler qualification and language support"),
    "research/reports/Orbit C++ qualification.md": ("orbit-goal", "C++ reference goal"),
    "research/reports/Orbit case checklist.md": ("orbit-checklist", "Orbit Lab case checklist"),
    "research/reports/Native mobile builds.md": ("mobile-builds", "Native Android and iOS builds"),
    "research/reports/Installer compatibility.md": ("installer-study", "Installer compatibility across 136 releases"),
    "research/suite/goal.md": ("suite-goal", "Suite goal and release checklist"),
    "research/suite/audit.md": ("suite-audit", "Audit of all 20 Wiz projects"),
    "research/suite/published.md": ("suite-published", "Published installers by tag"),
    "research/suite/candidates.md": ("suite-candidates", "Installer candidates by tag"),
    "research/suite/packaging.md": ("suite-packaging", "Rebuild and check installers"),
    "research/suite/mount-inspector.md": ("suite-mount-inspector", "CoreWiz native example"),
    "research/suite/benchmarks.md": ("suite-benchmarks", "Linux workload comparisons"),
    "research/results/README.md": ("lab-results", "Platform results and reproduction"),
    "research/research_notes/Compiler qualification and language support/test-semantics.md": ("test-semantics", "Language semantics and test oracles"),
    "research/research_notes/Compiler qualification and language support/test-abi.md": ("test-abi", "Native calling conventions and linking"),
    "research/research_notes/Compiler qualification and language support/test-builds.md": ("test-builds", "Offline builds and distribution"),
    "research/research_notes/Compiler qualification and language support/test-services.md": ("test-services", "Network and OS services"),
    "research/research_notes/Compiler qualification and language support/test-graphics.md": ("test-graphics", "Graphics, audio and input"),
    "research/research_notes/Compiler qualification and language support/compilers-infrastructure.md": ("compilers-infrastructure", "Compiler infrastructure"),
    "research/research_notes/Compiler qualification and language support/compilers-systems.md": ("compilers-systems", "Systems compilers"),
    "research/research_notes/Compiler qualification and language support/compilers-managed.md": ("compilers-managed", "Managed language AOT"),
    "research/research_notes/Compiler qualification and language support/compilers-dynamic.md": ("compilers-dynamic", "Dynamic languages"),
    "research/research_notes/Compiler qualification and language support/compilers-portable.md": ("compilers-portable", "Portable compiler inputs"),
    "research/research_notes/Compiler qualification and language support/languages-demand.md": ("languages-demand", "Language demand"),
    "research/research_notes/Compiler qualification and language support/languages-feasibility.md": ("languages-feasibility", "Language and target feasibility"),
    "research/research_notes/Native execution for ExeWiz/compilers.md": ("original-compilers", "Native compiler inputs"),
    "research/research_notes/Native execution for ExeWiz/platforms.md": ("original-platforms", "Platform requirements"),
    "research/research_notes/Native execution for ExeWiz/languages.md": ("original-languages", "Native language profiles"),
    "research/plan.md": ("earlier-plan", "Original portability plan"),
    "research/capabilities.md": ("earlier-capabilities", "Original capability map"),
    "research/findings.md": ("earlier-findings", "Earlier research findings"),
    "research/prior-art.md": ("earlier-prior-art", "Prior art"),
    "research/sources.md": ("earlier-sources", "Earlier sources"),
    "research/reports/Native execution for ExeWiz.md": ("native-study", "Native execution"),
    "research/reports/EWZ platform qualification.md": ("platform-checks", "Platform qualification checklist"),
    "research/reports/Testing native EWZ applications.md": ("conformance", "Testing native EWZ apps"),
    "research/research_notes/Testing native EWZ applications/semantics.md": ("semantics", "Language tests"),
    "research/research_notes/Testing native EWZ applications/media.md": ("media", "Graphics and sound tests"),
    "research/research_notes/Testing native EWZ applications/qualification.md": ("qualification", "Release qualification"),
    "research/launch.md": ("launch-study", "Native and WebAssembly launch times"),
}
EXAMPLES = {
    "scripts/stage_release.py": ("stage-release", "Verify release files and archived research"),
    "scripts/export_research.py": ("export-research", "Export the source and offline handbook"),
    "scripts/collect_local_suite.py": ("local-network-check", "Collect Linux platform results"),
    "research/results/6c75a21.json": ("platform-6c75a21", "Platform reports at 6c75a21"),
    "research/results/6c75a21-sum.json": ("sum-6c75a21", "Independent native builds at 6c75a21"),
    "research/results/6c75a21-artifacts.json": ("artifacts-6c75a21", "Workflow archive checksums at 6c75a21"),
    "research/results/hashwiz-compare_linux.py": ("hashwiz-py", "Reproduce the HashWiz timing trial"),
    "research/results/hashwiz-linux-i7-7600u.json": ("hashwiz-json", "HashWiz timing samples on Linux"),
    "research/results/bcbe5ab.json": ("platform-bcbe5ab", "Platform reports at bcbe5ab"),
    "research/results/bcbe5ab-sum.json": ("sum-bcbe5ab", "Independent native builds at bcbe5ab"),
    "research/results/bcbe5ab-artifacts.json": ("artifacts-bcbe5ab", "Workflow archive checksums at bcbe5ab"),
    "research/results/terminal-stream.json": ("terminal-stream", "Warm GrepWiz launches with two checksum libraries"),
    "research/results/target-stream.json": ("target-stream", "Verification times with two checksum libraries"),
    "research/results/reopen-local.tsv": ("reopen-local", "Linux x64 desktop pairs on a private display"),
    "scripts/collect_desktop_launches.py": ("collect-windows", "Check window records against the release matrix"),
    "research/suite/check_install.py": ("suite-check-install-py", "Install, launch and remove"),
    "research/suite/desktop.py": ("suite-desktop-py", "Check desktop launches"),
    "research/suite/desktop.ps1": ("suite-desktop-ps1", "Check the Windows main window"),
    "research/suite/desktop.swift": ("suite-desktop-swift", "Check macOS windows"),
    "research/suite/software_graphics.py": ("suite-software-graphics-py", "Prepare a Windows software rendering test"),
    "research/suite/package_apps.py": ("suite-package-apps-py", "Build suite installers"),
    "research/suite/releases.json": ("suite-releases-json", "Pinned application releases"),
    "research/results/reopen-linux-x64.tsv": ("reopen-linux-x64", "Two desktop launches on linux-x64"),
    "research/results/reopen-linux-arm64.tsv": ("reopen-linux-arm64", "Two desktop launches on linux-arm64"),
    "research/results/reopen-macos-arm64.tsv": ("reopen-macos-arm64", "Two desktop launches on macos-arm64"),
    "research/results/reopen-macos-x64.tsv": ("reopen-macos-x64", "Two desktop launches on macos-x64"),
    "research/results/windows-first.tsv": ("windows-first", "Windows launch failures and executable checksums"),
    "research/results/doc-links.tsv": ("doc-links", "Public release links in the DocWiz candidate"),
    "research/results/mesa-windows-arm64.tsv": ("mesa-windows-arm64", "Software-rendered Windows arm64 desktop launches"),
    "research/results/windows-mesa-partial.tsv": ("windows-mesa-partial", "Incomplete Windows x64 software rendering trial"),
    "research/suite/collection.py": ("collection-builder", "Build versioned installer collections"),
    "research/suite/collection.html": ("collection-template", "Installer library template"),
    "research/suite/audit.py": ("release-audit", "Read GitHub release metadata"),
    "research/suite/check_history.py": ("check-history", "Verify archived installer inputs"),
    "research/suite/history.py": ("build-history", "Package earlier releases"),
    "research/suite/terminal-main.go": ("terminal-source", "Terminal launcher source"),
    "research/suite/ewz-collection.yml": ("collection-workflow", "Build and verify the collection in CI"),
    "research/results/versioned-installers.tsv": ("versioned-installers", "Installer filenames, digests and targets"),
    "research/results/installer-inputs.tsv": ("installer-inputs", "Assets used to build each installer"),
    "research/results/7cd31c7.json": ("platform-7cd31c7", "Platform reports at 7cd31c7"),
    "research/results/7cd31c7-sum.json": ("sum-7cd31c7", "Five independent programs at 7cd31c7"),
    "research/results/7cd31c7-artifacts.json": ("artifacts-7cd31c7", "Workflow archive checksums at 7cd31c7"),
    "research/results/mesa-windows-x64.tsv": ("mesa-windows-x64", "Windows x64 desktop pairs after the cleanup fixes"),
    "research/results/e415a53-linux.json": ("platform-e415-local", "Eight Linux clients and the network check"),
    "research/results/d37e6bc.json": ("platform-d37", "Platform reports at d37e6bc"),
    "research/results/d37e6bc-sum.json": ("sum-d37", "Independent native builds at d37e6bc"),
    "research/results/d37e6bc-artifacts.json": ("artifacts-d37", "Workflow archive checksums at d37e6bc"),
    "research/results/08bb20b.json": ("platform-08bb", "Platform reports at 08bb20b"),
    "research/results/08bb20b-sum.json": ("sum-08bb", "Independent native builds at 08bb20b"),
    "research/results/08bb20b-artifacts.json": ("artifacts-08bb", "Workflow archive checksums at 08bb20b"),
    "research/results/linux-cli.tsv": ("linux-cli", "Direct and packaged command results"),
    "scripts/check_cli_names.py": ("cli-names", "Verify packaged command names"),
    "scripts/test_suite_evidence.py": ("suite-evidence", "Cross-check archived measurements"),
    ".github/workflows/installers.yml": ("installed-menu", "Native installer checks"),
    "scripts/snapshot_suite.py": ("suite-snapshot-suite", "Reproduce the suite snapshot"),
    "scripts/check_installed_menu.py": ("suite-check-installed-menu", "Check installed menu shortcuts"),
    "scripts/check_menu_linux.py": ("suite-check-menu-linux", "Test installed Linux windows"),
    "scripts/menu_sandbox.sh": ("suite-menu-sandbox", "Isolated Linux desktop"),
    "research/results/linux-menu.tsv": ("suite-linux-menu", "Linux desktop launch records"),
    "research/suite/candidate-SHA256SUMS": ("suite-candidate-sha256sums", "Current installer digests"),
    "research/suite/history-SHA256SUMS": ("suite-history-sha256sums", "Historical installer digests"),
    "research/suite/history.tsv": ("suite-history", "Historical release inputs"),
    "research/suite/compare.py": ("suite-compare", "Benchmark driver"),
    "research/suite/cli-linux-x64.json": ("suite-cli-linux-x64", "Raw CLI timings"),
    "research/suite/repositories.json": ("suite-repositories", "Wiz project inventory"),
    "research/suite/CoreWiz-LICENSE": ("suite-corewiz-license", "License for the CoreWiz snapshot"),
    ".github/workflows/release.yml": ("release-workflow", "Assemble and verify a release"),
    "scripts/stage_release.py": ("release-stage", "Collect kits and installers"),
    "scripts/test_stage_release.py": ("release-tests", "Release assembly tests"),
    "scripts/compare_target_checks.py": ("compare-target-checks", "Time the EWZ verification command"),
    "research/results/target-checks-linux.json": ("target-checks-linux", "Raw verification timings on Linux"),
    "scripts/check_mcp_installers.py": ("mcp-check-installers", "Replay the installer matrix over MCP"),
    "scripts/check_mcp_catalog.py": ("mcp-check-catalog", "Check Codex tool discovery"),
    "research/results/mcp-catalog-linux.json": ("mcp-linux", "Linux agent permissions and tool map"),
    "research/results/mcp-installers.tsv": ("mcp-targets", "Extraction results from McpWiz"),
    "research/results/installer-matrix.tsv": ("installer-matrix", "Installer digests and target checks"),
    "research/results/8d2514a.json": ("platform-8d", "Platform reports at 8d2514a"),
    "research/results/8d2514a-sum.json": ("sum-8d", "Independent native builds at 8d2514a"),
    "research/results/8d2514a-artifacts.json": ("artifacts-8d", "Workflow archive checksums at 8d2514a"),
    "research/results/8a0c58f.json": ("kit-archive", "Six-host results for the installed test kit"),
    "research/results/0d80da0.json": ("frame-archive", "Six-host results after the frame sampling fix"),
    "research/results/814c629-macos-arm64-js-failure.json": ("apple-stall", "Incomplete macOS frame samples"),
    "research/results/linux-x64-js-delayed.json": ("linux-stall", "Controlled frame delay"),
    "scripts/test_graphics.py": ("graphics-evidence", "Frame timing regression tests"),
    "research/results/d47205a.json": ("six-host-archive", "Six-host window and headless results"),
    "research/results/814c629.json": ("lab-archive", "First platform test archive"),
    "scripts/collect_suite_reports.py": ("lab-collector", "Report collector"),
    "scripts/fetch_native_reports.py": ("verified-download", "Verify and fetch a native workflow run"),
    "scripts/collect_source_reports.py": ("independent-collector", "Independent compiler report collector"),
    "scripts/test_source_reports.py": ("independent-checks", "Compiler report validation tests"),
    "scripts/check_terminal_linux.py": ("terminal-linux", "GrepWiz terminal comparison"),
    "scripts/check_offline_go.sh": ("offline-provision", "Offline Go provisioning"),
    "research/native/offline-png.sh": ("offline-go", "Isolated PNGInfo check"),
    "research/native/utf8count/main.go": ("utf8-go", "UTF-8 counter"),
    "tests/apps/rust/src/main.rs": ("rust-tally", "Rust Tally"),
    "tests/apps/go/main.go": ("go-tally", "Go Tally"),
    "tests/apps/c/src/http_probe.h": ("lab-http-probe", "C and C++ loopback client"),
    "tests/apps/c/src/main.c": ("c-tally", "C Tally"),
    "tests/apps/cpp/src/main.cpp": ("cpp-tally", "C++ Tally"),
    "tests/apps/csharp/src/Program.cs": ("csharp-tally", "C# Tally"),
    "tests/apps/java/src/Tally.java": ("java-tally", "Java Tally"),
    "sdk/conformance/Tally.csproj": ("dotnet-tally", "C# Tally project"),
    "tests/apps/js/src/main.mjs": ("js-tally", "JavaScript Tally"),
    "src/dotnet.rs": ("dotnet-adapter", "C# builder"),
    "src/lab/suite.rs": ("suite-driver", "Suite checks"),
    "src/lab/suite/display.rs": ("suite-display", "Suite window"),
    "src/lab/suite/morph.frag": ("suite-shader", "Cube and sphere shader"),
    "src/lab/suite/network.rs": ("suite-network", "Suite loopback checks"),
    "src/lab/suite/render.rs": ("suite-render", "Suite renderer"),
    "src/manager.rs": ("app-manager", "Application manager"),
    "src/package.rs": ("package-reader", "Package reader"),
    "src/package/native.rs": ("package-native", "Native package reader"),
    "research/native/pnginfo/main.go": ("pnginfo-src", "PNGInfo source"),
    "scripts/inspect_source_linux.py": ("linux-elf", "Compare ELF metadata and running programs"),
    "research/native/sum/linux-x64-dependencies.json": ("sum-deps", "Linux loader and library measurements"),
    "scripts/check_source.py": ("independent-test", "Direct and packaged compiler comparison"),
    "research/native/sum/main.rs": ("sum-rust", "Sum in Rust"),
    "research/native/sum/main.c": ("sum-c", "Sum in C"),
    "research/native/sum/main.cpp": ("sum-cpp", "Sum in C++"),
    "research/native/sum/main.cs": ("sum-csharp", "Sum in C#"),
    "research/native/sum/csharp-linux-x64.json": ("sum-aot-evidence", "Offline C# results"),
    "research/native/sum/offline-csharp.sh": ("sum-aot-replay", "Offline C# comparison"),
    "research/native/sum/main.go": ("sum-go", "Sum in Go"),
    "research/native/sum/offline.sh": ("sum-offline", "Offline compiler comparison"),
    "research/native/sum/linux-x64.json": ("sum-linux", "Sum executable and package digests"),
    "scripts/check_source_go.py": ("pnginfo-check", "PNG comparison"),
    "src/lab/project.rs": ("project-lab", "Independent project packaging"),
    "src/lab/source.rs": ("go-dev", "Native source compiler adapters"),
    "research/native/probe.go": ("go-probe", "Native Go probe"),
    "research/native/fixture/main.go": ("go-source", "Go sample source"),
    "research/native/host-runs.json": ("go-hosts", "Go host results"),
    "research/native/linux-x64.json": ("go-linux", "Go local results"),
    ".github/workflows/native-source.yml": ("native-ci", "Native test matrix"),
    "src/builder/native.rs": ("native-adapter", "Native builder"),
    "src/lab.rs": ("lab-host", "Tally host"),
    "src/lab/media.rs": ("lab-media", "Tally media fixture"),
    "src/lab/window.rs": ("lab-window", "Tally renderer"),
    "sdk/conformance/SHA256SUMS": ("lab-digests", "Tally archive checksums"),
    "sdk/conformance/SUITE-SHA256SUMS": ("platform-digests", "Platform sample checksums"),
    "scripts/check_suite.py": ("platform-driver", "Platform test driver"),
    "tests/apps/python/src/main.py": ("lab-python", "Tally Python implementation"),
    "scripts/check_lab.py": ("lab-check", "SDK sample checks"),
    "scripts/check_lab_window.py": ("lab-pixels", "Window comparison"),
    "tests/lab.rs": ("lab-tests", "SDK archive tests"),
    "tests/terminal.rs": ("terminal-tests", "Foreground command tests"),
    "research/measure.py": ("launch-driver", "Launch benchmark driver"),
    "research/workload.rs": ("launch-workload", "Rust benchmark workload"),
    "research/linux-x64.json": ("launch-results", "Linux x64 launch timings"),
    "examples/portable/Counter/main.lua": ("extra-0", "Counter Lua app"),
    "examples/portable/Greeting/main.wat": ("extra-1", "WASI greeting source"),
    "sdk/c/exewiz_sdk.h": ("extra-2", "C SDK"),
    "sdk/cpp/exewiz_sdk.hpp": ("extra-3", "C++ SDK"),
    "sdk/csharp/ExeWizSdk.cs": ("extra-4", "C# SDK"),
    "sdk/go/exewizsdk.go": ("extra-5", "Go SDK"),
    "sdk/java/ExeWizSdk.java": ("extra-6", "Java SDK"),
    "sdk/js/exewiz-sdk.mjs": ("extra-7", "Node SDK"),
    "sdk/lua/main.lua": ("extra-8", "Lua SDK example"),
    "sdk/python/exewiz_sdk.py": ("extra-9", "Python SDK"),
    "sdk/rust/exewiz_sdk.rs": ("extra-10", "Rust SDK"),
    "integrations/stage_export.py": ("extra-11", "Stage engine builds"),
    "integrations/github/actionlint.yaml": ("extra-12", "Runner labels"),
    "integrations/github/universal.yml": ("extra-13", "Distributed workflow"),
    "integrations/godot/addons/exewiz/plugin.cfg": ("extra-14", "Godot configuration"),
    "integrations/godot/addons/exewiz/plugin.gd": ("extra-15", "Godot plugin"),
    "integrations/unity/Assets/Editor/ExeWizExport.cs": ("extra-16", "Unity editor extension"),
    "examples/orbit.json": ("orbit-recipe", "Orbit recipe"),
    "examples/zipwiz.json": ("native-recipe", "Six-build recipe"),
    "examples/Orbit/index.html": ("orbit-game", "Orbit game source"),
    "examples/dotnet/HelloWiz/HelloWiz.csproj": ("dotnet-project", "HelloWiz project"),
    "examples/dotnet/HelloWiz/Program.cs": ("dotnet-source", "HelloWiz source"),
    "examples/dotnet/Info.plist": ("dotnet-plist", "Mac bundle metadata"),
    "examples/dotnet/recipe.json": ("dotnet-recipe", "HelloWiz recipe"),
}


# Index the pinned catalog. Never crawl a developer's untracked build folders.
EXAMPLES["tests/orbit/core/model.hpp"] = ("orbit-core-interface", "Shared C++ model interface")
EXAMPLES["tests/orbit/core/model.cpp"] = ("orbit-core-source", "Shared C++ implementation")
EXAMPLES["tests/orbit/core/test.cpp"] = ("orbit-core-tests", "Shared C++ tests")
PAGES["tests/orbit/README.md"] = ("orbit-project", "C++ Orbit Lab project")
PAGES["tests/orbit/desktop/README.md"] = ("orbit-desktop", "Orbit Lab on Linux, Windows and macOS")
EXAMPLES["tests/orbit.sha256"] = ("orbit-digest", "C++ Orbit Lab source digest")
PAGES["tests/orbit/ios/README.md"] = ("ios-app", "Orbit Lab for iOS")
PAGES["tests/orbit/android/README.md"] = ("android-app", "Orbit Lab for Android")
EXAMPLES[".github/workflows/orbit.yml"] = ("mobile-workflow", "C++ comparison workflow")
EXAMPLES["scripts/qualify_orbit.py"] = ("orbit-audit", "Audit C++ evidence")
EXAMPLES["scripts/orbit.py"] = ("mobile-driver", "C++ comparison driver")
EXAMPLES["scripts/orbit_build_checks.py"] = ("orbit-build-checks", "Check reviewed sources and compiler failures")
EXAMPLES["scripts/verify_orbit_offline.py"] = ("orbit-offline", "Offline C++ builds on Linux")
EXAMPLES["scripts/diagnostics/image_threads.cpp"] = ("orbit-image-threads", "Check image decoding on concurrent C++ threads")
EXAMPLES["scripts/orbit_scaling.py"] = ("orbit-scaling", "Measure C++ CPU workloads")
EXAMPLES["scripts/verify_orbit_tui_workers.py"] = ("orbit-tui-workers", "Compare concurrent terminal sessions under CPU limits")
EXAMPLES["scripts/verify_orbit_topology.py"] = ("orbit-topology", "Compare physical cores and sibling threads")
EXAMPLES["scripts/verify_orbit_workers.py"] = ("orbit-workers", "Verify C++ worker limits on Linux")
EXAMPLES["scripts/verify_orbit_presses.py"] = ("orbit-presses", "Check clicks between frames")
EXAMPLES["scripts/verify_tally_capacity.py"] = ("orbit-capacity", "Recover tally saves on a full Linux volume")
EXAMPLES["scripts/verify_tally_recovery.py"] = ("orbit-recovery", "Interrupt and recover a tally save")
EXAMPLES["scripts/verify_orbit_library_faults.py"] = ("orbit-library-faults", "Detect faulty native libraries on Linux")
EXAMPLES["scripts/verify_orbit_menu.py"] = ("orbit-menu", "Test Linux menu launches and retained settings")
EXAMPLES["scripts/orbit_android.cmake"] = ("orbit-android-profile", "Map temporary Android source directories")
EXAMPLES["scripts/orbit_android.gradle"] = ("orbit-gradle-profile", "Load comparison settings in Gradle")
EXAMPLES["scripts/orbit_msvc.cmake"] = ("orbit-msvc", "Reproducible MSVC comparison settings")
EXAMPLES["scripts/orbit_windows_rebuild.py"] = ("orbit-repeat-msvc", "Compare Windows builds across runners and paths")
EXAMPLES["scripts/orbit_repro.py"] = ("orbit-repro", "Compare all native desktop application bytes")
EXAMPLES["scripts/orbit_terminal.py"] = ("orbit-terminal", "Replay native and EWZ terminal launches")
EXAMPLES["scripts/orbit_install.py"] = ("orbit-install", "Rehearse signed desktop updates and recovery")
EXAMPLES["scripts/orbit_extension.py"] = ("orbit-extension", "Verify C and C++ calls across a shared library")
EXAMPLES["scripts/orbit_database.py"] = ("orbit-database", "Reproduce an interrupted database write")
EXAMPLES["scripts/orbit_transport.py"] = ("orbit-transport", "Loopback transport controls")
EXAMPLES["scripts/orbit_interaction.py"] = ("orbit-input", "Linux interaction checks")
EXAMPLES["scripts/orbit_windows_interaction.py"] = ("orbit-win-input", "Windows interaction checks")
EXAMPLES["scripts/compare_orbit_hosts.py"] = ("orbit-hosts", "Compare downloaded C++ artifacts")
PAGES["sdk/README.md"] = ("sdk-index", "SDK language inventory")
PAGES["tests/graphics/PROMPT.md"] = ("graphics-contract", "Independent graphics application specification")
PAGES["tests/apps/README.md"] = ("test-projects", "Standalone test projects")
EXAMPLES["scripts/build_test_apps.py"] = ("project-builder", "Build the language folders")
EXAMPLES["sdk/languages.json"] = ("sdk-languages", "Language catalog and extensions")
EXAMPLES["sdk/LINGUIST-LICENSE.txt"] = ("linguist-license", "Linguist license")
EXAMPLES["tests/apps/planned.tsv"] = ("planned-projects", "Suggested toolchains and first tests")
for key, item in json.loads((ROOT / "sdk/languages.json").read_bytes())["languages"].items():
    EXAMPLES[f"sdk/{key}/README.md"] = (f"language-{key}", item["name"] + " SDK status")
    if item["status"] != "Shared renderer":
        continue
    base = f"tests/apps/{key}/"
    PAGES[base + "README.md"] = (f"test-{key}", item["name"] + " test project")
    for link in re.findall(r"\]\(([^)]+)\)", (ROOT / base / "README.md").read_text(encoding="utf-8")):
        if base + link not in EXAMPLES:
            anchor = f"app-{key}-" + re.sub("[^a-z0-9]+", "-", link.lower())
            EXAMPLES[base + link] = (anchor, item["name"] + " " + link)


def internal_link(path, href):
    ref = urlsplit(href)
    if ref.scheme == "https":
        return href
    if ref.scheme or ref.netloc:
        raise ValueError(f"{path} contains an unsupported URL {href}")
    dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(ref.path))) if ref.path else path
    if dest == "sdk/conformance":
        dest = "sdk/conformance/README.md"
    if dest == "integrations/godot/addons/exewiz":
        dest = "integrations/godot/addons/exewiz/plugin.cfg"
    if dest not in PAGES and dest not in EXAMPLES:
        raise ValueError(f"Unknown link in {path} to {href}")
    page, _ = PAGES.get(dest) or EXAMPLES[dest]
    return "#" + page + ("-" + unquote(ref.fragment) if ref.fragment else "")


def build(output):
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    articles, index, links = [], [], set()
    anchors = set()

    for number, (path, (page, label)) in enumerate(PAGES.items(), 1):
        source = (ROOT / path).read_text(encoding="utf-8")
        source = re.sub(r'\A<p align="center"><img [^>\n]+></p>\n', "", source)
        if path == "README.md":
            source = re.sub(
                r'\A<h1 align="center">([^<\n]+)</h1>\n<p align="center">([^<\n]+)</p>',
                r'# \1\n\n\2',
                source,
            )
        tokens = md.parse(source)
        chapter = []
        for i, token in enumerate(tokens):
            if token.type == "heading_open":
                title = tokens[i + 1].content
                slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
                anchor = page if token.tag == "h1" else page + "-" + slug
                # Each research question may repeat the same subsection names.
                if path.startswith("research/") and token.tag != "h1":
                    base, n = anchor, 0
                    while anchor in anchors:
                        n += 1
                        anchor = f"{base}-{n}"
                if anchor in anchors:
                    raise ValueError(f"Repeated heading {anchor} in {path}")
                token.attrSet("id", anchor)
                anchors.add(anchor)
                if token.tag != "h1":
                    chapter.append((anchor, title))
            for child in token.children or []:
                if child.type == "link_open":
                    href = internal_link(path, child.attrGet("href"))
                    if href.startswith("#"):
                        links.add(href[1:])
                    child.attrSet("href", href)
        body = md.renderer.render(tokens, md.options, {})
        index.append((page, label, chapter))
        articles.append(
            f'<article aria-labelledby="{page}"><div class="section">{number:02} / {escape(label)}</div>'
            + body + '<a href="#top" class="back">Back to contents ↑</a></article>'
        )

    samples = []
    anchors.add("samples")
    articles.append(f'<article aria-labelledby="samples"><div class="section">{len(PAGES)+1:02} / Examples</div>'
                    '<h1 id="samples">Example files</h1><p>Save a copy to use with the instructions in the handbook. '
                    'Keep the folder structure shown alongside each filename.</p>')
    for path, (anchor, label) in EXAMPLES.items():
        anchors.add(anchor)
        samples.append((anchor, label))
        # All examples are UTF-8 text. Keep embedded downloads reproducible
        # even when a Windows checkout has converted line endings.
        data = (ROOT / path).read_text(encoding="utf-8").encode("utf-8")
        encoded = b64encode(data).decode("ascii")
        source = escape(data.decode("utf-8"))
        # Preserve the line references in research citations, checking their bounds.
        if any(link.startswith(anchor + "-L") for link in links):
            lines = source.splitlines(keepends=True)
            for i, line in enumerate(lines):
                line_id = f"{anchor}-L{i + 1}"
                if line_id in links:
                    anchors.add(line_id)
                    lines[i] = f'<span id="{line_id}">{line}</span>'
            source = "".join(lines)
        articles.append(
            f'<h2 id="{anchor}">{escape(label)}</h2><p><code>{escape(path)}</code></p>'
            f'<p><a download="{Path(path).name}" href="data:application/octet-stream;base64,{encoded}">Save {Path(path).name}</a></p>'
            f'<details><summary>Read source</summary><pre><code>{source}</code></pre></details>'
        )
    articles.append('<a href="#top" class="back">Back to contents ↑</a></article>')
    index.append(("samples", "Example files", samples))
    missing = links.difference(anchors)
    if missing:
        raise ValueError("Broken local links: " + ", ".join(sorted(missing)))

    nav = []
    for i, (page, label, headings) in enumerate(index, 1):
        nav.append(f'<a href="#{page}"><span>{i:02}</span>{escape(label)}</a>')
        for anchor, title in headings:
            nav.append(f'<a class="topic" href="#{anchor}">{escape(title)}</a>')

    version = re.search(r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(encoding="utf-8"), re.M)[1]
    template = (ROOT / "scripts/manual.html").read_text(encoding="utf-8")
    mark = (ROOT / "site/assets/exewiz.svg").read_text(encoding="utf-8").strip()
    page = (template.replace("@@VERSION@@", escape(version))
            .replace("@@MARK@@", f'<span aria-hidden="true">{mark}</span>')
            .replace("@@NAV@@", "\n".join(nav)))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(page.replace("@@ARTICLES@@", "\n".join(articles)).encode("utf-8"))
    print(f"Built {output} from {len(PAGES)} guides and {len(EXAMPLES)} examples. Checked {len(links)} local destinations.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/ExeWiz-Manual.html")
    build(parser.parse_args().output)
