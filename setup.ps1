param([switch]$X86)

# Install only into the current directory; never request elevation or install a driver.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$sdk = Join-Path $root 'sdk'
$staging = Join-Path $root '.setup'
$env:ANDROID_HOME = $sdk
$env:ANDROID_USER_HOME = Join-Path $root '.android'
$env:ANDROID_AVD_HOME = Join-Path $env:ANDROID_USER_HOME 'avd'
$env:JAVA_HOME = Join-Path $root 'jdk'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Download-Checked([string]$url, [string]$target, [string]$hash) {
    if (Test-Path -LiteralPath $target) {
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $target).Hash -eq $hash) {
            Write-Host "Archive deja telechargee et verifiee : $target"
            return
        }
        Remove-Item -LiteralPath $target -Force
    }
    Write-Host "Telechargement : $url"
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $target
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $target).Hash -ne $hash) {
        Remove-Item -LiteralPath $target -Force
        throw 'La verification SHA-256 a echoue. Installation interrompue.'
    }
}
function Extract-Zip([string]$archive, [string]$destination) {
    # PowerShell 5.1's Expand-Archive fails on some Google ZIP directory entries.
    # Create parent directories explicitly, then extract each entry with .NET.
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [void][IO.Directory]::CreateDirectory($destination)
    $base = [IO.Path]::GetFullPath($destination).TrimEnd('\') + '\'
    $zip = [IO.Compression.ZipFile]::OpenRead([IO.Path]::GetFullPath($archive))
    try {
        # Stop before extraction when Windows' legacy path limit would be exceeded.
        foreach ($entry in $zip.Entries) {
            $length = $base.Length + $entry.FullName.Length
            if ($length -ge 240) {
                throw "Chemin trop long pour Windows ($length caracteres). Fermez cette fenetre, deplacez tout le dossier Android-portable-Windows vers un chemin court comme C:\Users\<votre-nom>\AP, puis relancez Preparer.bat."
            }
        }
        foreach ($entry in $zip.Entries) {
            $name = $entry.FullName.Replace('/', '\')
            if ([string]::IsNullOrWhiteSpace($name)) { continue }
            if ([IO.Path]::IsPathRooted($name)) { throw 'Chemin absolu interdit dans le ZIP.' }
            $target = [IO.Path]::GetFullPath((Join-Path $base $name))
            if (-not $target.StartsWith($base, [StringComparison]::OrdinalIgnoreCase)) {
                throw 'Chemin hors du dossier interdit dans le ZIP.'
            }
            if ($name.EndsWith('\')) {
                [void][IO.Directory]::CreateDirectory($target)
            } else {
                [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $false)
            }
        }
    } finally {
        $zip.Dispose()
    }
}
function Check-Exit([string]$step) {
    if ($LASTEXITCODE -ne 0) { throw "$step a echoue (code $LASTEXITCODE)." }
}

try {
    if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -notin @('AMD64', 'x86')) {
        throw 'Windows x64 est requis ; ARM64 n est pas pris en charge par ce script.'
    }
    Write-Host 'Preparation locale Android 10 - correctif chemins v3. Aucun pilote ni droit administrateur ne sera demande.'
    Write-Host 'Le telechargement des outils Android est soumis aux conditions Google :'
    Write-Host 'https://developer.android.com/studio/terms'
    $consent = Read-Host 'Acceptez-vous ces conditions pour telecharger les outils ? (o/n)'
    if ($consent -notmatch '^[oOyY]$') { throw 'Conditions non acceptees : aucune installation effectuee.' }
    $profile = Join-Path $root '.runtime\profile'
    $env:USERPROFILE = $profile
    $env:HOME = $profile
    $env:APPDATA = Join-Path $profile 'AppData\Roaming'
    $env:LOCALAPPDATA = Join-Path $profile 'AppData\Local'
    $env:TEMP = Join-Path $root '.runtime\temp'
    $env:TMP = $env:TEMP
    $env:ANDROID_SDK_ROOT = $sdk
    # Java normally reads user.home independently of USERPROFILE.
    $env:JAVA_TOOL_OPTIONS = '-Duser.home="' + $profile + '"'
    New-Item -ItemType Directory -Force -Path $staging, $sdk, $env:ANDROID_AVD_HOME, $env:APPDATA, $env:LOCALAPPDATA, $env:TEMP | Out-Null

    if (-not (Test-Path (Join-Path $root 'python\python.exe'))) {
        $archive = Join-Path $staging 'python.tar.gz'
        Download-Checked 'https://github.com/astral-sh/python-build-standalone/releases/download/20261201/cpython-3.13.18%2B20261201-x86_64-pc-windows-msvc-install_only.tar.gz' $archive 'f8d22ea1ca7274e0f48910911c0082b5b0562b1dd254d1aafa56887a2b4eee10'
        if (Test-Path (Join-Path $root 'python')) { throw 'Dossier python incomplet deja present : renommez-le avant de recommencer.' }
        & tar.exe -xzf $archive -C $root
        Check-Exit 'Extraction Python'
        if (-not (Test-Path (Join-Path $root 'python\python.exe'))) { throw 'Archive Python inattendue.' }
    }
    # Avoid nested quotes: Windows PowerShell 5.1 can strip them in native arguments.
    & (Join-Path $root 'python\python.exe') -c 'import tkinter'
    Check-Exit 'Verification Python/Tkinter'
    Write-Host 'Python et Tkinter disponibles.'

    if (-not (Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe'))) {
        $archive = Join-Path $staging 'jdk.zip'
        Download-Checked 'https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_x64_windows_hotspot_21.0.13.1_2.zip' $archive 'bbebea1469996b276683c9299c227b294f85c847039c82633218186a4ad4fbf2'
        $unpack = Join-Path $staging 'jdk-extract'
        if (Test-Path $unpack) { Remove-Item -Recurse -Force -LiteralPath $unpack }
        if (Test-Path $env:JAVA_HOME) { throw 'Dossier jdk incomplet deja present : renommez-le avant de recommencer.' }
        Extract-Zip $archive $unpack
        $jdkDir = @(Get-ChildItem -LiteralPath $unpack -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'bin\java.exe') })
        if ($jdkDir.Count -ne 1) { throw 'Archive JDK inattendue.' }
        Move-Item -LiteralPath $jdkDir[0].FullName -Destination $env:JAVA_HOME
    }

    $manager = Join-Path $sdk 'cmdline-tools\latest\bin\sdkmanager.bat'
    if (-not (Test-Path $manager)) {
        $archive = Join-Path $staging 'cmdline-tools.zip'
        Download-Checked 'https://dl.google.com/android/repository/commandlinetools-win-13114758_latest.zip' $archive '98b565cb657b012dae6794cefc0f66ae1efb4690c699b78a614b4a6a3505b003'
        $unpack = Join-Path $staging 'tools-extract'
        if (Test-Path $unpack) { Remove-Item -Recurse -Force -LiteralPath $unpack }
        Extract-Zip $archive $unpack
        $dest = Join-Path $sdk 'cmdline-tools\latest'
        if (Test-Path $dest) { throw 'Dossier cmdline-tools/latest incomplet : renommez-le avant de recommencer.' }
        New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
        Move-Item -LiteralPath (Join-Path $unpack 'cmdline-tools') -Destination $dest
    }
    Write-Host 'Veuillez lire et accepter individuellement les licences SDK demandees ci-dessous.'
    & $manager "--sdk_root=$sdk" --licenses
    Check-Exit 'Acceptation des licences'
    $image = 'system-images;android-29;google_apis;x86_64'
    $avdName = 'PortableAndroid'
    if ($X86) {
        $image = 'system-images;android-29;google_apis;x86'
        $avdName = 'PortableAndroid32'
    }
    Write-Host "Telechargement de l emulation et de l image Android 10 pour $avdName (plusieurs Go possibles)."
    & $manager "--sdk_root=$sdk" 'platform-tools' 'emulator' 'platforms;android-29' 'build-tools;29.0.3' $image
    Check-Exit 'Installation SDK'
    $avdIni = Join-Path $env:ANDROID_AVD_HOME ($avdName + '.ini')
    if (-not (Test-Path $avdIni)) {
        $avdManager = Join-Path $sdk 'cmdline-tools\latest\bin\avdmanager.bat'
        Write-Host 'Creation de l appareil Android 10. Si une question sur un profil apparait, repondez no.'
        & $avdManager create avd -n $avdName -k $image --path (Join-Path $env:ANDROID_AVD_HOME ($avdName + '.avd'))
        Check-Exit 'Creation AVD'
    } else { Write-Host 'AVD existant conserve, aucune donnee effacee.' }
    Write-Host "Preparation terminee. Lancez Lancer.bat et choisissez l AVD $avdName."
} catch {
    Write-Host "ERREUR : $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
