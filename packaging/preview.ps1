# Run from a native Windows PowerShell session with Rust, Git and tar.exe.
[CmdletBinding()]
param(
    [string]$OutputDirectory = $env:EXEWIZ_PREVIEW_DIR,
    [switch]$Manual
)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Build the Windows kit on Windows.' }

function Invoke-PreviewTool {
    param([string]$Tool, [string[]]$Arguments)
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed with exit code $LASTEXITCODE" }
}

$sourceRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Push-Location -LiteralPath $sourceRoot
try {
    $hostLine = rustc -vV | Select-String '^host: '
    if ($LASTEXITCODE) { throw 'Install stable Rust and the native Windows build tools.' }
    $triple = $hostLine.Line.Substring(6).Trim()
    switch -Regex ($triple) {
        '^x86_64-pc-windows-' { $arch = 'x64' }
        '^aarch64-pc-windows-' { $arch = 'arm64' }
        default { throw "Unsupported host $triple" }
    }
    if ($env:CARGO_BUILD_TARGET -and $env:CARGO_BUILD_TARGET -ne $triple) {
        throw 'Use the native Rust host target for the preview build.'
    }
    $target = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'target' }
    $buildArgs = @('--locked','--release','--target-dir',$target)
    if ($env:CARGO_BUILD_TARGET) { $target = Join-Path $target $triple }
    Invoke-PreviewTool 'cargo' (@('build') + $buildArgs)
    Invoke-PreviewTool 'cargo' (@('test') + $buildArgs)
    $bin = (Resolve-Path -LiteralPath (Join-Path $target 'release')).Path
    $cli = Join-Path $bin 'ewiz.exe'
    $version = ((& $cli --version) -split ' ')[-1]
    if ($LASTEXITCODE -or $version -notmatch '^\d+\.\d+\.\d+[-+.\w]*$') { throw 'Unexpected CLI version' }
    if (-not $OutputDirectory) { $OutputDirectory = 'dist' }
    $output = (New-Item -ItemType Directory -Force -Path $OutputDirectory).FullName
    $destination = Join-Path $output "ExeWiz-$version-windows-$arch.zip"
    if (Test-Path -LiteralPath $destination) { throw "Move the existing archive before rebuilding $destination" }

    $stage = (New-Item -ItemType Directory -Path (Join-Path $output ('.stage-' + [guid]::NewGuid().ToString('N')))).FullName
    $archive = Join-Path $stage 'kit.zip'
    $play = Join-Path $stage 'Orbit.ewz'
    $install = Join-Path $stage 'Orbit-Setup.ewz'
    $manualFile = Join-Path $stage 'ExeWiz-Manual.html'
    $counter = Join-Path $stage 'VisitCounter.ewz'
    $hello = Join-Path $stage 'HelloWasi.ewz'
    try {
        Invoke-PreviewTool $cli @('build','examples/portable/Counter','--name','Visit Counter','--id','org.exewiz.counter','-o',$counter,'--test')
        Invoke-PreviewTool $cli @('build','examples/portable/Greeting/main.wat','--name','Hello WASI','--id','org.exewiz.greeting','-o',$hello,'--test')
        Invoke-PreviewTool $cli @('pack','examples/orbit.json','-o',$play,'--test')
        Invoke-PreviewTool $cli @('quick','examples/Orbit','--name','Orbit','--id','org.exewiz.orbit','--install','-o',$install,'--test')
        $files = @('-a','-cf',$archive,'-C',$bin,'ExeWiz.exe','ewiz.exe','-C',$stage,'Orbit.ewz','Orbit-Setup.ewz','VisitCounter.ewz','HelloWasi.ewz')
        if ($Manual -or $env:EXEWIZ_BUILD_MANUAL -eq '1') {
            Invoke-PreviewTool 'python' @('scripts/build_manual.py','--output',$manualFile)
            $files += 'ExeWiz-Manual.html'
        }
        $files += @('-C',$sourceRoot,'README.md','TERMINAL.md','ARCHITECTURE.md','packaging/README.md','packaging/macos/smoke.sh',
            'docs/packaging.md','docs/updates.md','docs/macos-testing.md','docs/troubleshooting.md',
            'docs/compression.md','docs/dotnet.md','site/assets/exewiz.svg',
            'LICENSE','NOTICE','notices/README.md','notices/dependency-versions.txt',
            'notices/dependency-licenses.txt','notices/upstream-license-addenda.txt',
            'notices/ZipWiz/LICENSE','notices/ZipWiz/NOTICE',
            'examples/Orbit/index.html','examples/orbit.json','examples/zipwiz.json',
            'examples/dotnet/HelloWiz/HelloWiz.csproj','examples/dotnet/HelloWiz/Program.cs',
            'examples/dotnet/Info.plist','examples/dotnet/recipe.json')
        $files += @('docs/build.md','docs/doctor.md','docs/portable.md',
            'docs/sdk.md','docs/storage.md','docs/engines.md',
            'docs/distributed.md','examples/portable/Counter/main.lua','examples/portable/Greeting/main.wat',
            'sdk/c/exewiz_sdk.h','sdk/cpp/exewiz_sdk.hpp','sdk/csharp/ExeWizSdk.cs',
            'sdk/go/exewizsdk.go','sdk/java/ExeWizSdk.java','sdk/js/exewiz-sdk.mjs',
            'sdk/lua/main.lua','sdk/python/exewiz_sdk.py','sdk/rust/exewiz_sdk.rs',
            'integrations/stage_export.py','integrations/github/actionlint.yaml','integrations/github/universal.yml',
            'integrations/godot/addons/exewiz/plugin.cfg','integrations/godot/addons/exewiz/plugin.gd','integrations/unity/Assets/Editor/ExeWizExport.cs')
        Invoke-PreviewTool 'tar.exe' $files
        Invoke-PreviewTool 'tar.exe' @('-tf',$archive) | Out-Null
        [IO.File]::Move($archive,$destination)
        Write-Output "Created $destination"
    } finally {
        foreach ($file in @($archive,$play,$install,$counter,$hello,$manualFile)) {
            if (Test-Path -LiteralPath $file -PathType Leaf) { Remove-Item -LiteralPath $file }
        }
        [IO.Directory]::Delete($stage,$false)
    }
} finally {
    Pop-Location
}
