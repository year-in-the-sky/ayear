# Rechenrechner wach halten (moderner Standby trennt das Netz, dann sind SSH und Jobs nicht erreichbar)
# Rechtsklick -> "Mit PowerShell ausfuehren".
#
#   D = dauerhaft am Netzteil: Bildschirm-Aus fuehrt nicht mehr in den Standby, Deckel zu = nichts tun,
#       Netzwerk bleibt im Standby verbunden. Fragt nach Administratorrechten. Vorherige Werte werden
#       in Wachhalten-vorher.txt gesichert.
#   R = Rueckgaengig: die gesicherten Werte wiederherstellen (Administratorrechte).
#   F = nur solange dieses Fenster offen ist (keine Rechte noetig, aendert nichts dauerhaft).
# Akkubetrieb bleibt unveraendert.

$sicherung = Join-Path $PSScriptRoot 'Wachhalten-vorher.txt'
$SUB_VIDEO   = '7516b95f-f776-4464-8c53-06167f40cc99'; $VIDEOIDLE = '3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e'
$SUB_BUTTONS = '4f971e89-eebd-4455-a8de-9e59040e7347'; $LIDACTION = '5ca83367-6e45-459f-a27b-476b1d01c936'
$SUB_NONE    = 'fea3413e-7e05-4911-9a71-700331f1c294'; $CONNSTBY  = 'f15576e8-98b7-4186-b944-eafa664402d9'
$einst = @(
    @{ Name = 'Bildschirm aus (Netz)';           Sub = $SUB_VIDEO;   Set = $VIDEOIDLE; Wert = 0 },
    @{ Name = 'Deckel schliessen (Netz)';        Sub = $SUB_BUTTONS; Set = $LIDACTION; Wert = 0 },
    @{ Name = 'Netzwerk im Standby (Netz)';      Sub = $SUB_NONE;    Set = $CONNSTBY;  Wert = 1 }
)

function Get-AcWert($sub, $set) {
    $z = powercfg /query SCHEME_CURRENT $sub $set | Select-String 'Wechselstromeinstellung|AC Power Setting'
    if ($z) { [Convert]::ToInt32(($z.Line -split ':')[-1].Trim(), 16) } else { $null }
}

function Test-Admin {
    ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
}

Write-Host "Aktuell (Netzbetrieb):" -ForegroundColor Cyan
foreach ($e in $einst) { "  {0,-30} {1}" -f $e.Name, (Get-AcWert $e.Sub $e.Set) }
Write-Host "  (Bildschirm: Sekunden, 0 = nie; Deckel: 0 = nichts tun, 1 = Energie sparen; Netzwerk: 1 = an)"
Write-Host ""
Write-Host "D = dauerhaft wach am Netzteil   R = rueckgaengig   F = nur solange dieses Fenster offen ist" -ForegroundColor Cyan
$wahl = (Read-Host "Auswahl [F]").ToUpper()
if (-not $wahl) { $wahl = 'F' }

if ($wahl -in 'D', 'R' -and -not (Test-Admin)) {
    Start-Process powershell.exe -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    exit
}

switch ($wahl) {
    'D' {
        if (-not (Test-Path $sicherung)) {
            $einst | ForEach-Object { "{0};{1};{2}" -f $_.Sub, $_.Set, (Get-AcWert $_.Sub $_.Set) } |
                Set-Content -Encoding utf8 $sicherung
            Write-Host "Vorherige Werte gesichert: $sicherung"
        }
        foreach ($e in $einst) { powercfg /setacvalueindex SCHEME_CURRENT $e.Sub $e.Set $e.Wert }
        powercfg /change standby-timeout-ac 0
        powercfg /setactive SCHEME_CURRENT
        Write-Host "Gesetzt: Am Netzteil bleibt der Rechner wach und im Netz." -ForegroundColor Green
    }
    'R' {
        if (-not (Test-Path $sicherung)) { Write-Host "Keine Sicherung gefunden." -ForegroundColor Yellow; break }
        foreach ($z in Get-Content $sicherung) {
            $sub, $set, $wert = $z -split ';'
            if ($wert -ne '') { powercfg /setacvalueindex SCHEME_CURRENT $sub $set $wert }
        }
        powercfg /setactive SCHEME_CURRENT
        Remove-Item $sicherung
        Write-Host "Vorherige Werte wiederhergestellt." -ForegroundColor Green
    }
    default {
        $sig = '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
        $k = Add-Type -MemberDefinition $sig -Name Wach -Namespace Galvatron -PassThru
        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
        [void]$k::SetThreadExecutionState([uint32]'0x80000003')
        Write-Host "Der Rechner bleibt wach, solange dieses Fenster offen ist (Deckel zu schlaeft trotzdem)." -ForegroundColor Green
        Read-Host "Enter zum Beenden"
        [void]$k::SetThreadExecutionState([uint32]'0x80000000')
        return
    }
}

Write-Host ""
Write-Host "Jetzt (Netzbetrieb):" -ForegroundColor Cyan
foreach ($e in $einst) { "  {0,-30} {1}" -f $e.Name, (Get-AcWert $e.Sub $e.Set) }
Read-Host "Enter zum Schliessen"
