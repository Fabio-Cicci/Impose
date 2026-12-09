# Installazione di Impose per Windows. Si avvia con doppio clic su «Installa Impose.cmd».
# Non richiede i diritti di amministratore: installa nel profilo dell'utente.
$ErrorActionPreference = "Stop"
$App   = "Impose"
$Src   = Join-Path $PSScriptRoot $App
$Dest  = Join-Path $env:LOCALAPPDATA "Programs\$App"
$Exe   = Join-Path $Dest "$App.exe"
$Guid  = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"   # WebView2 Runtime

function Fine($msg, $code) { Write-Host ""; Write-Host $msg; Write-Host ""; Read-Host "Premi Invio per chiudere"; exit $code }

if (-not (Test-Path (Join-Path $Src "$App.exe"))) {
    Fine "Cartella '$App' non trovata accanto all'installatore. Estrai tutto lo ZIP e riprova." 1
}
Write-Host "== Installazione di $App =="

# 1. i file scaricati da internet vengono bloccati da Windows: senza sblocco il motore dell'interfaccia non parte
Write-Host "1/5  Sblocco dei file scaricati..."
Get-ChildItem -Path $PSScriptRoot -Recurse -File | Unblock-File -ErrorAction SilentlyContinue

# 2. .NET Framework 4.8 (usato dall'interfaccia); presente di serie in Windows 10 aggiornato e Windows 11
Write-Host "2/5  Controllo di .NET Framework..."
$rel = (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full" -ErrorAction SilentlyContinue).Release
if (-not $rel -or $rel -lt 528040) {
    Write-Host "     .NET Framework 4.8 non trovato: lo scarico e lo installo (serve la connessione a internet)."
    try {
        $net = Join-Path $env:TEMP "ndp48-x86-x64-allos-enu.exe"
        Invoke-WebRequest -UseBasicParsing "https://go.microsoft.com/fwlink/?linkid=2088631" -OutFile $net
        Start-Process -FilePath $net -ArgumentList "/q", "/norestart" -Verb RunAs -Wait
        Write-Host "     Se Windows lo richiede, riavvia il PC e rilancia l'installatore."
    } catch {
        Write-Host "     Installazione automatica non riuscita: installa .NET Framework 4.8 da microsoft.com e rilancia."
    }
}

# 3. WebView2 Runtime (il motore con cui Impose mostra l'interfaccia)
Write-Host "3/5  Controllo di WebView2..."
function Has-WebView2 {
    foreach ($k in "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$Guid",
                   "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$Guid",
                   "HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$Guid") {
        $v = (Get-ItemProperty $k -ErrorAction SilentlyContinue).pv
        if ($v -and $v -ne "0.0.0.0") { return $true }
    }
    return $false
}
if (-not (Has-WebView2)) {
    Write-Host "     WebView2 non trovato: lo scarico e lo installo (serve la connessione a internet)."
    try {
        $wv = Join-Path $env:TEMP "MicrosoftEdgeWebview2Setup.exe"
        Invoke-WebRequest -UseBasicParsing "https://go.microsoft.com/fwlink/p/?LinkId=2124703" -OutFile $wv
        Start-Process -FilePath $wv -ArgumentList "/silent", "/install" -Wait
    } catch {
        Write-Host "     Installazione automatica non riuscita: cerca 'WebView2 Runtime Evergreen' su microsoft.com."
    }
}

# 4. copia del programma
Write-Host "4/5  Copia in $Dest ..."
Get-Process -Name $App -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
New-Item -ItemType Directory -Force -Path (Split-Path $Dest) | Out-Null
Copy-Item -Recurse -Force $Src $Dest
Get-ChildItem -Path $Dest -Recurse -File | Unblock-File -ErrorAction SilentlyContinue

# 5. collegamenti (Desktop e menu Start) e disinstallazione
Write-Host "5/5  Creazione dei collegamenti..."
$sh = New-Object -ComObject WScript.Shell
$links = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "$App.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Programs")) "$App.lnk"))
foreach ($l in $links) {
    $s = $sh.CreateShortcut($l); $s.TargetPath = $Exe; $s.WorkingDirectory = $Dest; $s.IconLocation = $Exe; $s.Save()
}
$unin = @'
@echo off
echo Disinstallazione di Impose...
taskkill /im Impose.exe /f >nul 2>&1
del "%USERPROFILE%\Desktop\Impose.lnk" >nul 2>&1
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Impose.lnk" >nul 2>&1
cd /d "%TEMP%"
rmdir /s /q "%LOCALAPPDATA%\Programs\Impose"
echo Fatto. I tuoi lavori restano nella cartella dei dati di Impose.
pause
'@
Set-Content -Path (Join-Path $Dest "Disinstalla Impose.cmd") -Value $unin -Encoding ASCII

Write-Host ""
Write-Host "Installazione completata. Avvio di $App..."
Start-Process -FilePath $Exe -WorkingDirectory $Dest
Start-Sleep -Seconds 2
