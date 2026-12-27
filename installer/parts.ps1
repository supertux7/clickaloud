# Used by Setup.exe. Gets the parts the app needs (Python and its packages) into the app's own folder. Nothing on the PC gets changed.
param([string]$Target)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$UvVersion = '0.14.0'
$UvHash = '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f'

function Get-File($url, $file) {
    $curl = Join-Path "$env:SystemRoot" 'System32\curl.exe'
    if (Test-Path $curl) {
        & $curl -L --fail --silent --show-error --retry 5 --retry-delay 3 -o $file $url
        if ($LASTEXITCODE -ne 0) { throw "This could not be downloaded: $url  Check the internet connection and run Setup again." }
    } else {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest $url -OutFile $file -UseBasicParsing
    }
}

function Install-Runtime {
    # The Microsoft part that most programs need. Usually it is already there.
    $have = $true
    foreach ($f in @('vcruntime140_1.dll', 'msvcp140.dll')) {
        if (-not (Test-Path (Join-Path "$env:SystemRoot" "System32\$f"))) { $have = $false }
    }
    if ($have) { return }
    'Installing a Microsoft part, Windows may ask for permission'
    $setup = Join-Path $env:TEMP 'vc_redist-Clickaloud.exe'
    Get-File 'https://aka.ms/vs/17/release/vc_redist.x64.exe' $setup
    $sign = Get-AuthenticodeSignature $setup
    if ($sign.Status -ne 'Valid' -or "$($sign.SignerCertificate.Subject)" -notmatch 'O=Microsoft Corporation') {
        Remove-Item $setup -Force -ErrorAction SilentlyContinue
        throw 'The Microsoft download is damaged, so it was not started. Run Setup again.'
    }
    $run = Start-Process $setup -ArgumentList '/install', '/passive', '/norestart' -PassThru
    $null = $run.Handle
    $run.WaitForExit()
    Remove-Item $setup -Force -ErrorAction SilentlyContinue
    if (@(0, 1638, 3010) -notcontains $run.ExitCode) { throw "The Microsoft part could not be installed (code $($run.ExitCode))." }
}

function Get-Uv {
    $folder = Join-Path $Target "tools\uv-$UvVersion"
    $uv = Join-Path $folder 'uv.exe'
    if (Test-Path $uv) { return $uv }
    if (Test-Path $folder) { Remove-Item $folder -Recurse -Force }      # half finished last time
    New-Item -ItemType Directory -Force $folder | Out-Null
    $zip = Join-Path $folder 'uv.zip'
    Get-File "https://github.com/astral-sh/uv/releases/download/$UvVersion/uv-x86_64-pc-windows-msvc.zip" $zip
    if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $UvHash) {
        Remove-Item $zip -Force
        throw 'A download was damaged. Run Setup again.'
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, $folder)
    Remove-Item $zip -Force
    return $uv
}

function Invoke-Uv {
    # uv writes its progress to the error stream, which PowerShell would take for a failure.
    $ErrorActionPreference = 'Continue'
    & $script:Uv @args 2>&1 | ForEach-Object { "$_" }
}

try {
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'This needs 64-bit Windows.' }
    $runtime = Join-Path $Target 'runtime'
    $python = Join-Path $runtime 'python.exe'
    $list = Join-Path $Target 'requirements.txt'
    $mark = Join-Path $runtime 'ready.txt'
    $now = Get-Content $list -Raw
    if ((Test-Path $python) -and (Test-Path $mark) -and ((Get-Content $mark -Raw) -eq $now)) {
        'All parts are already there'
        exit 0
    }
    Install-Runtime
    'Getting the setup tool'
    $script:Uv = Get-Uv
    $env:UV_CACHE_DIR = Join-Path $Target 'tools\cache'                  # its own, so nothing stays behind anywhere else
    if (-not (Test-Path (Join-Path $runtime 'python312.dll'))) {
        'Getting Python'
        $box = Join-Path $Target 'tools\python'
        foreach ($old in @($box, $runtime)) { if (Test-Path $old) { Remove-Item $old -Recurse -Force } }
        Invoke-Uv python install 3.12 --install-dir $box --no-bin --no-registry
        if ($LASTEXITCODE -ne 0) { throw 'Python could not be downloaded. Check the internet connection and run Setup again.' }
        $new = Get-ChildItem $box -Directory | Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and (Test-Path (Join-Path $_.FullName 'python312.dll')) } | Select-Object -First 1
        if (-not $new) { throw 'Python did not arrive complete. Run Setup again.' }
        Move-Item $new.FullName $runtime
        Remove-Item $box -Recurse -Force -ErrorAction SilentlyContinue
    }
    'Getting the parts of the app, about 250 MB'
    Invoke-Uv pip install --python $python --break-system-packages -r $list
    if ($LASTEXITCODE -ne 0) { throw 'Some parts could not be downloaded. Check the internet connection and run Setup again.' }
    $old = Join-Path $Target '.venv'                                     # from versions before there was a real Setup
    if (Test-Path $old) { Remove-Item $old -Recurse -Force -ErrorAction SilentlyContinue }
    Remove-Item $env:UV_CACHE_DIR -Recurse -Force -ErrorAction SilentlyContinue
    [IO.File]::WriteAllText($mark, $now)
    'Everything is ready'
    exit 0
} catch {
    "PROBLEM: $($_.Exception.Message)"
    exit 1
}
