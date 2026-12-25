# Install the latest ExeWiz on Windows (no administrator rights needed):
#   irm https://github.com/BatchRouter/ExeWiz/releases/latest/download/install.ps1 | iex
# Set $env:EXEWIZ_VERSION = '0.5.2' first to pick a version.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $repo = 'https://github.com/BatchRouter/ExeWiz'

    $machine = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
    $arch = switch ($machine) { 'AMD64' { 'x64' } 'ARM64' { 'arm64' } default { throw "ExeWiz needs 64-bit Windows (found $machine)." } }

    if ($env:EXEWIZ_VERSION) {
        $version = $env:EXEWIZ_VERSION.TrimStart('v')
    } else {
        # releases/latest answers with a redirect to .../tag/vX.Y.Z
        $request = [Net.WebRequest]::Create("$repo/releases/latest")
        $request.AllowAutoRedirect = $false
        $response = $request.GetResponse()
        $version = ($response.Headers['Location'] -split '/v')[-1]
        $response.Close()
    }
    if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Could not find the latest ExeWiz version.' }

    $file = "ExeWiz-$version-windows-$arch-setup.exe"
    $base = "$repo/releases/download/v$version"
    $dir = Join-Path ([IO.Path]::GetTempPath()) ('exewiz-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $dir | Out-Null
    try {
        Write-Host "Installing ExeWiz $version for Windows $arch..."
        $setup = Join-Path $dir $file
        Invoke-WebRequest -UseBasicParsing -Uri "$base/$file" -OutFile $setup
        $sums = (Invoke-WebRequest -UseBasicParsing -Uri "$base/SHA256SUMS").Content
        if ($sums -is [byte[]]) { $sums = [Text.Encoding]::UTF8.GetString($sums) }
        $line = $sums -split "`n" | Where-Object { ($_ -split '\s+')[1] -replace '^\*', '' -eq $file } | Select-Object -First 1
        if (-not $line) { throw "$file is not listed in SHA256SUMS." }
        $expected = ($line -split '\s+')[0]
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $setup).Hash
        if ($actual -ne $expected) { throw "Checksum mismatch for $file." }

        $process = Start-Process -FilePath $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/TASKS=associate,addtopath' -Wait -PassThru
        if ($process.ExitCode -ne 0) { throw "Setup exited with code $($process.ExitCode)." }

        # Make ewiz usable in this window too, without reopening it.
        $app = Join-Path $env:LOCALAPPDATA 'Programs\ExeWiz'
        if (($env:Path -split ';') -notcontains $app) { $env:Path = "$env:Path;$app" }
        Write-Host "Installed ExeWiz $version to $app"
        Write-Host 'Done. Double-click any .ewz file to run it, or run: ewiz --help'
    } finally {
        Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
