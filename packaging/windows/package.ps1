# Build the ExeWiz Windows installer from already built release binaries.
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Version,
    [ValidateSet('x64', 'arm64')] [string] $Arch = 'x64',
    [Parameter(Mandatory)] [string] $BinaryDir,
    [Parameter(Mandatory)] [string] $OutputDir,
    [string] $Compiler
)
$ErrorActionPreference = 'Stop'
if ($Version -cnotmatch '^\d+\.\d+\.\d+$') { throw 'Expected a semantic version.' }
if (-not $Compiler) {
    foreach ($dir in @(${env:ProgramFiles(x86)}, $env:ProgramFiles) | Where-Object { $_ }) {
        $candidate = Join-Path $dir 'Inno Setup 6\ISCC.exe'
        if (Test-Path -LiteralPath $candidate) { $Compiler = $candidate; break }
    }
    if (-not $Compiler) { throw 'Inno Setup 6 is required. Pass its ISCC.exe with -Compiler.' }
}
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$bin = (Resolve-Path -LiteralPath $BinaryDir).Path
$out = (New-Item -ItemType Directory -Force -Path $OutputDir).FullName
$payload = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ('exewiz-setup-' + [guid]::NewGuid().ToString('N')))
try {
    foreach ($exe in 'ExeWiz.exe', 'ewiz.exe') {
        $path = Join-Path $bin $exe
        if ([Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($path)) -match 'vcruntime') {
            throw "$exe needs the Visual C++ runtime, which a fresh Windows does not have. See .cargo/config.toml."
        }
        Copy-Item -LiteralPath $path -Destination $payload
    }
    foreach ($file in 'LICENSE', 'NOTICE', 'README.md') { Copy-Item -LiteralPath (Join-Path $root $file) -Destination $payload }
    Copy-Item -LiteralPath (Join-Path $root 'notices') -Destination (Join-Path $payload 'notices') -Recurse
    $native = if ($Arch -eq 'x64') { 'x64compatible' } else { 'arm64' }
    & $Compiler /Qp "/DVersion=$Version" "/DArch=$Arch" "/DNativeArch=$native" "/DPayloadDir=$($payload.FullName)" "/DDistDir=$out" "/DSourceDir=$root" (Join-Path $PSScriptRoot 'setup.iss')
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup exited with status $LASTEXITCODE." }
} finally {
    Remove-Item -LiteralPath $payload.FullName -Recurse -Force
}
Get-Item -LiteralPath (Join-Path $out "ExeWiz-$Version-windows-$Arch-setup.exe")
