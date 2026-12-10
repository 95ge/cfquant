param(
    [string]$SdkPath = 'D:\android-sdk',
    [string]$GradlePath = 'D:\gradle\gradle-8.14.3\bin\gradle.bat',
    [string]$CachePath = 'D:\gradle\cfquant-cache',
    [string]$TempPath = 'D:\android-build\cfquant-temp',
    [ValidateSet('debug', 'beta')][string]$BuildType = 'debug'
)
$ErrorActionPreference = 'Stop'
$projectPath = Split-Path $PSScriptRoot -Parent
foreach ($directory in @($CachePath, $TempPath)) { New-Item -ItemType Directory -Force -Path $directory | Out-Null }
if (!(Test-Path -LiteralPath $SdkPath) -or !(Test-Path -LiteralPath $GradlePath)) { throw 'Set SdkPath / GradlePath to installed tools on drive D.' }
$env:ANDROID_HOME = $SdkPath
$env:ANDROID_SDK_ROOT = $SdkPath
$env:ANDROID_USER_HOME = Join-Path $SdkPath '.android'
$env:GRADLE_USER_HOME = $CachePath
$env:TEMP = $TempPath
$env:TMP = $TempPath
$env:npm_config_cache = 'D:\.npm-cache'
Push-Location $projectPath
try {
    & npm.cmd run android:sync
    if ($LASTEXITCODE -ne 0) { throw 'Web build or native sync failed.' }
    $debugKey = Join-Path $CachePath 'cfquant-debug.keystore'
    if (!(Test-Path -LiteralPath $debugKey)) {
        & keytool -genkeypair -keystore $debugKey -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Android Debug,O=Android,C=US'
        if ($LASTEXITCODE -ne 0) { throw 'Unable to create the debug signing key on drive D.' }
    }
    # Match the launcher JVM to the build JVM, avoiding a separate daemon and its loopback socket.
    $gradleDirectory = Split-Path (Split-Path $GradlePath -Parent) -Parent
    $launcher = Get-ChildItem (Join-Path $gradleDirectory 'lib') -Filter 'gradle-gradle-cli-main-*.jar' | Select-Object -First 1
    $agent = Get-ChildItem (Join-Path $gradleDirectory 'lib/agents') -Filter 'gradle-instrumentation-agent-*.jar' | Select-Object -First 1
    if (!$launcher -or !$agent) { throw 'This build script requires Gradle 8.14.3.' }
    $vmOptions = @('-Xmx1536m', '-Dfile.encoding=UTF-8', '-Duser.country=CN', '-Duser.language=zh', '-Duser.variant')
    foreach ($module in @('java.base/java.lang', 'java.base/java.lang.invoke', 'java.base/java.util',
        'java.prefs/java.util.prefs', 'java.base/java.nio.charset', 'java.base/java.net',
        'java.base/java.util.concurrent.atomic', 'java.xml/javax.xml.namespace')) {
        $vmOptions += "--add-opens=$module=ALL-UNNAMED"
    }
    foreach ($module in @('jdk.compiler/com.sun.tools.javac.api', 'jdk.compiler/com.sun.tools.javac.util')) {
        $vmOptions += "--add-exports=$module=ALL-UNNAMED"
    }
    $gradleTask = if ($BuildType -eq 'beta') { 'assembleBeta' } else { 'assembleDebug' }
    & java @vmOptions "-javaagent:$($agent.FullName)" -jar $launcher.FullName "-Dorg.gradle.jvmargs=$($vmOptions -join ' ')" -p android --no-daemon $gradleTask
    if ($LASTEXITCODE -ne 0) { throw 'Android build failed.' }
    New-Item -ItemType Directory -Force -Path artifacts | Out-Null
    $version = (Get-Content -LiteralPath package.json -Raw -Encoding UTF8 | ConvertFrom-Json).version
    $artifactPath = "artifacts/cfquant-mobile-$version-$BuildType.apk"
    Copy-Item -LiteralPath "android/app/build/outputs/apk/$BuildType/app-$BuildType.apk" -Destination $artifactPath
    Get-FileHash $artifactPath -Algorithm SHA256
} finally { Pop-Location }
