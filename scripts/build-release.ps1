Param(
  [string]$KeystoreProps = "D:\TrackingSystem\EmployeeMonitoringSystem\host-app\android\keystore.properties"
)
$ErrorActionPreference = "Stop"
$root = "D:\TrackingSystem\EmployeeMonitoringSystem\host-app"
if (!(Test-Path $KeystoreProps)) { throw "Missing $KeystoreProps. Create it from keystore.properties.example after generating your keystore." }
Set-Location $root
npm run build
npx cap sync android
Set-Location "$root\android"
$env:JAVA_HOME = $env:JAVA_HOME # use existing; Gradle user properties already points to JDK21
.\gradlew.bat assembleRelease
$apk = "$root\android\app\build\outputs\apk\release\app-release.apk"
if (!(Test-Path $apk)) { throw "Release APK not found at $apk" }
$hash = (Get-FileHash $apk -Algorithm SHA256).Hash.ToLower()
Write-Output "APK=$apk"
Write-Output "SHA256=$hash"
Get-Item $apk | Select-Object FullName,Length,LastWriteTime
