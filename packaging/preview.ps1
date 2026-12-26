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
    foreach ($exe in 'ExeWiz.exe', 'ewiz.exe') {
        $path = Join-Path $bin $exe
        if ([Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($path)) -match 'vcruntime') {
            throw "$exe needs the Visual C++ runtime, which a fresh Windows does not have. See .cargo/config.toml."
        }
    }
    if (-not $OutputDirectory) { $OutputDirectory = 'dist' }
    $output = (New-Item -ItemType Directory -Force -Path $OutputDirectory).FullName
    $destination = Join-Path $output "ExeWiz-$version-windows-$arch.zip"
    if (Test-Path -LiteralPath $destination) { throw "Move the existing archive before rebuilding $destination" }

    $stage = (New-Item -ItemType Directory -Path (Join-Path $output ('.stage-' + [guid]::NewGuid().ToString('N')))).FullName
    $archive = Join-Path $stage 'kit.zip'
    $manualFile = Join-Path $output 'ExeWiz-Manual.html'
    try {
        # The kit carries only the two programs, the README and the licences they need.
        # Examples, guides and SDKs stay in the repository; the manual is a separate download.
        if ($Manual -or $env:EXEWIZ_BUILD_MANUAL -eq '1') {
            Invoke-PreviewTool 'python' @('scripts/build_manual.py','--output',$manualFile)
        }
        $files = @('-a','-cf',$archive,'-C',$bin,'ExeWiz.exe','ewiz.exe',
            '-C',$sourceRoot,'README.md',
            'LICENSE','NOTICE','notices/README.md','notices/dependency-versions.txt',
            'notices/dependency-licenses.txt','notices/upstream-license-addenda.txt',
            'notices/ZipWiz/LICENSE','notices/ZipWiz/NOTICE')
        Invoke-PreviewTool 'tar.exe' $files
        Invoke-PreviewTool 'tar.exe' @('-tf',$archive) | Out-Null
        [IO.File]::Move($archive,$destination)
        Write-Output "Created $destination"
    } finally {
        if (Test-Path -LiteralPath $archive -PathType Leaf) { Remove-Item -LiteralPath $archive }
        [IO.Directory]::Delete($stage,$false)
    }
} finally {
    Pop-Location
}
