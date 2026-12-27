# Builds dist\JobPilot.apk (Android WebView shell for a JobPilot server on your PC).
# Needs the toolchain in $env:ANDROID_BUILD_ROOT (default D:\AndroidBuild): jdk\, sdk\ (platforms;android-34, build-tools;34.0.0).
$ErrorActionPreference = "Stop"
$root = if ($env:ANDROID_BUILD_ROOT) { $env:ANDROID_BUILD_ROOT } else { "D:\AndroidBuild" }
$env:JAVA_HOME = (Get-ChildItem "$root\jdk" -Directory | Select-Object -First 1).FullName
$jb = "$env:JAVA_HOME\bin"
$bt = "$root\sdk\build-tools\34.0.0"
$jar = "$root\sdk\platforms\android-34\android.jar"
$src = "$PSScriptRoot\android"
$out = "$root\work"; Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$out\cls", "$out\dex", "$out\res" | Out-Null
$dist = if ($env:DIST) { $env:DIST } else { "$(Split-Path $PSScriptRoot)\dist" }
New-Item -ItemType Directory -Force $dist | Out-Null

& "$bt\aapt2.exe" compile --dir "$src\res" -o "$out\res"
if ($LASTEXITCODE) { throw "aapt2 compile failed" }
& "$bt\aapt2.exe" link -o "$out\base.apk" -I $jar --manifest "$src\AndroidManifest.xml" `
    --java "$out\gen" --min-sdk-version 24 --target-sdk-version 34 (Get-ChildItem "$out\res\*.flat").FullName
if ($LASTEXITCODE) { throw "aapt2 link failed" }
$files = (Get-ChildItem "$src\src", "$out\gen" -Recurse -Filter *.java).FullName
& "$jb\javac.exe" --release 11 -classpath $jar -d "$out\cls" $files
if ($LASTEXITCODE) { throw "javac failed" }
& "$bt\d8.bat" --lib $jar --min-api 24 --output "$out\dex" (Get-ChildItem "$out\cls" -Recurse -Filter *.class).FullName
if ($LASTEXITCODE) { throw "d8 failed" }
Copy-Item "$out\base.apk" "$out\unsigned.apk"
Push-Location "$out\dex"; & "$jb\jar.exe" uf "$out\unsigned.apk" classes.dex; Pop-Location
& "$bt\zipalign.exe" -f -p 4 "$out\unsigned.apk" "$out\aligned.apk"
if ($LASTEXITCODE) { throw "zipalign failed" }

# Signing key is created once and kept outside the repo; reuse it so future builds can update the installed app.
$ks = "$root\jobpilot.keystore"
if (-not (Test-Path $ks)) {
    & "$jb\keytool.exe" -genkeypair -keystore $ks -alias jobpilot -keyalg RSA -keysize 2048 -validity 10000 `
        -storepass jobpilot123 -keypass jobpilot123 -dname "CN=JobPilot"
}
& "$bt\apksigner.bat" sign --ks $ks --ks-key-alias jobpilot --ks-pass pass:jobpilot123 --key-pass pass:jobpilot123 `
    --out "$dist\JobPilot.apk" "$out\aligned.apk"
if ($LASTEXITCODE) { throw "apksigner failed" }
& "$bt\apksigner.bat" verify "$dist\JobPilot.apk"
Write-Host "Built: $dist\JobPilot.apk"
