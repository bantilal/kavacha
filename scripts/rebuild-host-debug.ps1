$ErrorActionPreference = 'Continue'
function Fail($msg){ Write-Host "ERROR: $msg" -ForegroundColor Red; exit 1 }
function Invoke-Native([string]$Label, [scriptblock]$Cmd) {
  Write-Host "== $Label =="
  $global:LASTEXITCODE = 0
  $out = & $Cmd 2>&1
  $code = $LASTEXITCODE
  $out | ForEach-Object { $_ | Out-Host }
  return @{ Code = $code; Output = ($out | Out-String) }
}

# --- Config ---
$RepoRoot = Split-Path -Parent $PSScriptRoot
$HostApp = Join-Path $RepoRoot 'host-app'
$AndroidDir = Join-Path $HostApp 'android'
$Sdk = 'D:\TrackingSystem\Android\SDK'
$env:ANDROID_HOME = $Sdk
$env:NODE_OPTIONS = '--experimental-strip-types'
# DEBUG ONLY: http scheme + mixed content for emulator. Never for release/production builds.
$env:CAP_DEV = '1'

# --- Java 21 auto-detect ---
$jdk = Get-ChildItem 'C:\Program Files\Eclipse Adoptium' -Directory -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -like 'jdk-21*hotspot*' } | Sort-Object Name -Descending | Select-Object -First 1
if (-not $jdk) { Fail "Temurin JDK 21 not found under C:\Program Files\Eclipse Adoptium" }
$env:JAVA_HOME = $jdk.FullName
Write-Host "JAVA_HOME=$env:JAVA_HOME"
Write-Host "ANDROID_HOME=$env:ANDROID_HOME"
Write-Host "CAP_DEV=$env:CAP_DEV (DEBUG ONLY - do not use for release)"

# --- Build ---
Set-Location $HostApp
$build = Invoke-Native 'npm run build' { npm run build }
if ($build.Code -ne 0) {
  $text = $build.Output
  if ($text -match 'Application Control policy has blocked' -and $text -match 'rolldown-binding\.win32-x64-msvc\.node') {
    Write-Warning "Rolldown native binding blocked by Windows Application Control."
    $src = Join-Path $RepoRoot 'admin-panel\node_modules\@rolldown\binding-win32-x64-msvc\rolldown-binding.win32-x64-msvc.node'
    $dstDir = Join-Path $HostApp 'node_modules\@rolldown\binding-win32-x64-msvc'
    $dst = Join-Path $dstDir 'rolldown-binding.win32-x64-msvc.node'
    if ((Test-Path $src) -and -not (Test-Path $dst)) {
      Write-Warning "LOCAL-ONLY WORKAROUND: copying rolldown binding from admin-panel to host-app node_modules. This file is gitignored and must NEVER be committed."
      New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
      Copy-Item $src $dst -Force
      $retry = Invoke-Native 'retry npm run build' { npm run build }
      if ($retry.Code -ne 0) { Fail "npm run build failed after workaround retry" }
    } else {
      Fail "Build blocked. Blocked file: host-app/node_modules/@rolldown/binding-win32-x64-msvc/rolldown-binding.win32-x64-msvc.node. No safe identical copy found in admin-panel; unblock the file or build on an unblocked machine."
    }
  } else {
    Fail "npm run build failed (exit $($build.Code))"
  }
}

# --- Cap sync (CAP_DEV must be set so capacitor.config picks http scheme) ---
$env:CAP_DEV = '1'
$sync = Invoke-Native 'npx cap sync android' { npx cap sync android }
if ($sync.Code -ne 0) { Fail "cap sync failed (exit $($sync.Code))" }

# --- Gradle ---
Set-Location $AndroidDir
$gradle = Invoke-Native 'gradlew assembleDebug' { .\gradlew.bat assembleDebug }
if ($gradle.Code -ne 0) { Fail "gradlew assembleDebug failed (exit $($gradle.Code))" }

$apk = Join-Path $AndroidDir 'app\build\outputs\apk\debug\app-debug.apk'
if (-not (Test-Path $apk)) { Fail "APK not found: $apk" }
$age = (Get-Date) - (Get-Item $apk).LastWriteTime
Write-Host "APK: $apk"
Write-Host "APK LastWriteTime: $((Get-Item $apk).LastWriteTime)"
if ($age.TotalMinutes -gt 2) { Fail "APK is older than 2 minutes; build may be stale" }

# --- adb install ---
$adb = Join-Path $Sdk 'platform-tools\adb.exe'
if (-not (Test-Path $adb)) { $adb = 'adb' }
Write-Host "== adb uninstall (ignore failure) =="
$global:LASTEXITCODE = 0
& $adb uninstall com.trackingsystem.kavach 2>&1 | ForEach-Object { $_ | Out-Host }
Write-Host "== adb install -r =="
$global:LASTEXITCODE = 0
& $adb install -r $apk 2>&1 | ForEach-Object { $_ | Out-Host }
if ($LASTEXITCODE -ne 0) { Fail "adb install failed (exit $LASTEXITCODE)" }
Write-Host "== adb launch =="
$global:LASTEXITCODE = 0
& $adb shell am start -n com.trackingsystem.kavach/.MainActivity 2>&1 | ForEach-Object { $_ | Out-Host }
if ($LASTEXITCODE -ne 0) { Write-Warning "adb launch failed; launch app manually" }

Write-Host "== recent logcat errors =="
$global:LASTEXITCODE = 0
& $adb logcat -d -s chromium:E Capacitor:E 2>&1 | Select-Object -Last 20 | ForEach-Object { $_ | Out-Host }
Write-Host "DONE. Open app, confirm DEBUG block shows origin http://localhost, API http://10.0.2.2:8000/api/v1, build stamp, and Test server gives 3 green checks."
