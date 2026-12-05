# Visual Studio 2022 Build Tools mit C/C++-Workload still installieren (Admin).
# So auf dem Rechenrechner am 2026-12-05 gelaufen (MSVC 19.44).
$ErrorActionPreference = 'Stop'
$d = Join-Path $env:TEMP 'vsinst'; New-Item -ItemType Directory -Force $d | Out-Null
$exe = Join-Path $d 'vs_BuildTools.exe'
Invoke-WebRequest -UseBasicParsing 'https://aka.ms/vs/17/release/vs_BuildTools.exe' -OutFile $exe
$sig = Get-AuthenticodeSignature $exe
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Microsoft Corporation') { throw 'Signatur ungueltig' }
$p = Start-Process $exe -ArgumentList '--quiet','--wait','--norestart','--nocache',
    '--add','Microsoft.VisualStudio.Workload.VCTools','--includeRecommended' -Wait -PassThru
"Installer exit: $($p.ExitCode)"
