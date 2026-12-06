# Portable local APK builder for SYNBAI H3 Colab (ASCII-safe for PowerShell 5.1 & 7)
param(
    [switch]$DebugOnly
)
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$tools = Join-Path $root 'tools'
$jdk = Join-Path $tools 'jdk17'
$sdk = Join-Path $tools 'android-sdk'
$gradle = Join-Path $tools 'gradle-8.11.1\bin\gradle.bat'

if (!(Test-Path (Join-Path $jdk 'bin\java.exe'))) { throw "JDK 17 missing: $jdk" }
if (!(Test-Path (Join-Path $sdk 'platforms\android-35'))) { throw "Android SDK 35 missing: $sdk" }
if (!(Test-Path $gradle)) { throw "Gradle missing: $gradle" }

$env:JAVA_HOME = $jdk
$env:ANDROID_HOME = $sdk
$env:ANDROID_SDK_ROOT = $sdk
$env:GRADLE_USER_HOME = Join-Path $tools '.gradle-home'
$env:PATH = "$jdk\bin;$sdk\platform-tools;$tools\gradle-8.11.1\bin;$env:PATH"

$escapedSdk = $sdk.Replace('\', '\\')
"sdk.dir=$escapedSdk" | Set-Content -Encoding ASCII (Join-Path $root 'local.properties')

Push-Location $root
try {
    $tasks = if ($DebugOnly) { @(':api:test', ':app:assembleDebug') } else { @(':api:test', ':app:assembleRelease') }
    & $gradle --no-daemon @tasks
    if ($LASTEXITCODE -ne 0) { throw "Gradle build failed with exit code $LASTEXITCODE" }

    $dist = Join-Path $root 'dist'
    New-Item -ItemType Directory -Force -Path $dist | Out-Null
    $srcApk = if ($DebugOnly) {
        Join-Path $root 'app\build\outputs\apk\debug\app-debug.apk'
    } else {
        Join-Path $root 'app\build\outputs\apk\release\app-release.apk'
    }
    if (!(Test-Path $srcApk)) { throw "APK not found: $srcApk" }
    $dstApk = Join-Path $dist 'synbai-h3-colab.apk'
    Copy-Item -Force $srcApk $dstApk
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $fs = [System.IO.File]::OpenRead($dstApk)
        try { $hash = ([System.BitConverter]::ToString($sha.ComputeHash($fs))).Replace('-', '') } finally { $fs.Dispose() }
    } finally { $sha.Dispose() }
    $sizeMb = [math]::Round((Get-Item $dstApk).Length / 1MB, 2)
    Write-Output "BUILD_OK: $dstApk ($sizeMb MB) SHA256=$hash"
} finally {
    Pop-Location
}
