#Requires -Version 7.0
[CmdletBinding()]
param(
    [ValidatePattern('^\d+\.\d+\.\d+$')]
    [string]$Version = '1.3.10',
    [string]$OutDirectory = (Join-Path $PSScriptRoot 'dist'),
    [Parameter(Mandatory)]
    [string]$NsisDirectory,
    [switch]$SkipRestore
)

$ErrorActionPreference = 'Stop'
$runtimeVersion = '10.0.15'
$runtimeId = 'win-x64'
$project = Join-Path $PSScriptRoot 'offset_feedback/ResolveOffsetFeedback.csproj'
$build = Join-Path $PSScriptRoot ".build/package-$Version"
$artifacts = Join-Path $build 'artifacts'
$packages = Join-Path $build 'packages'
$stage = Join-Path $build ([guid]::NewGuid().ToString('N'))
$env:DOTNET_CLI_HOME = Join-Path $build 'dotnet-home'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_ADD_GLOBAL_TOOLS_TO_PATH = '0'
$env:DOTNET_GENERATE_ASPNET_CERTIFICATE = 'false'
$dotnetArgs = @(
    '--runtime', $runtimeId, '--artifacts-path', $artifacts,
    "-p:RuntimeFrameworkVersion=$runtimeVersion", '-p:TargetLatestRuntimePatch=false'
)

$NsisDirectory = (Resolve-Path -LiteralPath $NsisDirectory).Path
$installerCompiler = Join-Path $NsisDirectory 'makensis.exe'
$nsisLicense = Join-Path $NsisDirectory 'COPYING'
if (-not (Test-Path -LiteralPath $installerCompiler -PathType Leaf) -or
    -not (Test-Path -LiteralPath $nsisLicense -PathType Leaf)) {
    throw 'Pass the root of an NSIS installation or portable distribution.'
}

$launcherSource = Join-Path $PSScriptRoot 'launcher'
$launcherVersion = Select-String -LiteralPath (Join-Path $launcherSource 'CMakeLists.txt') -Pattern '^project\(NudgeLauncher VERSION (\d+\.\d+\.\d+) '
if ($launcherVersion.Matches[0].Groups[1].Value -ne $Version) {
    throw 'The package and launcher versions differ.'
}
$displayVersion = Select-String -LiteralPath (Join-Path $PSScriptRoot 'element_settings.py') -Pattern '^APP_VERSION = "(\d+\.\d+\.\d+)"$'
if ($displayVersion.Matches[0].Groups[1].Value -ne $Version) {
    throw 'The package and OLED display versions differ.'
}

$buildLine = Select-String -LiteralPath (Join-Path $PSScriptRoot 'element_settings.py') -Pattern '^APP_BUILD = (\d+)$'
$buildNumber = [int]$buildLine.Matches[0].Groups[1].Value
$OutDirectory = [IO.Path]::GetFullPath($OutDirectory)
$binaryName = "Nudge-$Version-$runtimeId"
$sourceName = "Nudge-$Version-source"
$installerName = "$binaryName-setup.exe"
$outputNames = @("$binaryName.zip", "$sourceName.zip", $installerName, 'SHA256SUMS.txt')
foreach ($file in $outputNames) {
    if (Test-Path -LiteralPath (Join-Path $OutDirectory $file)) {
        throw "Output already exists: $file. Choose a fresh output directory or release version."
    }
}

if (-not $SkipRestore) {
    dotnet restore $project @dotnetArgs --packages $packages --source https://api.nuget.org/v3/index.json '-p:SelfContained=true'
    if ($LASTEXITCODE -ne 0) { throw 'The pinned .NET runtime restore failed.' }
}

$binary = Join-Path $stage $binaryName
$source = Join-Path $stage $sourceName
$reader = Join-Path $binary 'reader'
New-Item -ItemType Directory -Path $binary, $source | Out-Null
$launcherBuild = Join-Path $build 'launcher'
cmake -S $launcherSource -B $launcherBuild -G 'Visual Studio 17 2022' -A x64
if ($LASTEXITCODE -ne 0) { throw 'Windows launcher configuration failed.' }
cmake --build $launcherBuild --config Release
if ($LASTEXITCODE -ne 0) { throw 'Windows launcher build failed.' }
Copy-Item -LiteralPath (Join-Path $launcherBuild 'Release/Nudge.exe') -Destination $binary

dotnet publish $project @dotnetArgs --no-restore --self-contained true --configuration Release --output $reader '-p:DebugType=None'
if ($LASTEXITCODE -ne 0) { throw 'The self-contained readback helper build failed.' }

$runtimeConfig = Get-Content -LiteralPath (Join-Path $reader 'ResolveOffsetFeedback.runtimeconfig.json') -Raw | ConvertFrom-Json
$runtimeFrameworks = @($runtimeConfig.runtimeOptions.includedFrameworks)
if ($runtimeFrameworks.Count -ne 2 -or @($runtimeFrameworks | Where-Object Version -ne $runtimeVersion).Count) {
    throw "The helper must include both pinned .NET $runtimeVersion runtimes."
}

$notices = Join-Path $binary 'licenses/dotnet'
New-Item -ItemType Directory -Path $notices | Out-Null
Copy-Item -LiteralPath $nsisLicense -Destination (Join-Path $binary 'licenses/NSIS-COPYING.txt')
foreach ($framework in $runtimeFrameworks) {
    $packName = "$($framework.name.ToLowerInvariant()).runtime.$runtimeId"
    $packRoot = Join-Path $packages "$packName/$runtimeVersion"
    $packNotices = @(Get-ChildItem -LiteralPath $packRoot -File | Where-Object {
        $_.Name -match '^(LICENSE(\.TXT)?|THIRD-PARTY-NOTICES\.TXT)$'
    })
    if (-not ($packNotices | Where-Object Name -Match '^LICENSE')) {
        throw "No license found for $($framework.name) $runtimeVersion."
    }
    foreach ($notice in $packNotices) {
        Copy-Item -LiteralPath $notice.FullName -Destination (Join-Path $notices "$($framework.name)-$($notice.Name)")
    }
}

$sourceFiles = @(
    'README.md', 'LICENSE', 'CHANGELOG.md', 'THIRD_PARTY_NOTICES.md', 'Run-Nudge.cmd', 'Nudge.ico',
    'Run-Nudge-Display-Preview.cmd', 'display_playthrough.py', 'screensaver_playthrough.py',
    'linux/INSTALL.md', 'linux/README.md', 'linux/RIPPLE-PREVIEW.md',
    'element_dual_kb.py', 'configure_kb2.py', 'Configure Kb 2.cmd', 'Kb2.json', 'START HERE.txt', 'eclipse_probe.py', 'element_calibration.py', 'element_capture_one.py', 'element_capture_one_stock.py', 'element_display.py',
    'element_edit.py', 'element_edit_controls.py', 'element_focus.py', 'element_hid.py', 'element_windows_edit.py',
    'element_brand.py', 'element_palettes.py', 'element_keys.py', 'element_glyphs.py', 'element_idle.py', 'element_layout.py', 'element_logo.py', 'element_motion.py', 'element_patterns.py', 'element_ofx.py', 'element_pointer.py', 'element_spread.py', 'element_spread_grid.py', 'element_preferences_window.py', 'element_settings_assets.py', 'element_settings_assets_hidpi.py',
    'element_assignments.py', 'element_readout.py', 'element_resolve.py', 'element_ripple.py', 'element_settings.py', 'element_tray.py',
    'element_value_map.py', 'element_workers.py', 'element_workflow.py', 'mf_offset.py',
    'tangent_managed.py', 'tangent_native.py', 'fixture_ofx_rows.py'
)
$sourceFiles += @(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'docs') -File |
    Where-Object Extension -In '.md', '.png', '.svg' |
    ForEach-Object { "docs/$($_.Name)" })

function Copy-ReleaseFiles([string]$destination, [string[]]$files) {
    foreach ($file in $files) {
        $inputFile = Get-Item -LiteralPath (Join-Path $PSScriptRoot $file)
        if ($inputFile.PSIsContainer -or ($inputFile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Invalid package source at $file."
        }
        $target = Join-Path $destination $file
        New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($target)) -Force | Out-Null
        Copy-Item -LiteralPath $inputFile.FullName -Destination $target
    }
}

Copy-ReleaseFiles $binary $sourceFiles
$sourceFiles += @('Package.ps1', '.gitignore', '.github/FUNDING.yml',
    'installer/Nudge.nsi', 'launcher/CMakeLists.txt', 'launcher/Main.cpp', 'launcher/PanelBeater.rc.in',
    'nudge_linux.py', 'element_linux_focus.py', 'element_linux_hdr.py', 'element_linux_hid.py',
    'element_linux_kwin.py', 'element_linux_remote.py', 'element_linux_transport.py',
    'linux/70-nudge-element.rules', 'linux/check_x11.py', 'linux/check_kwin.py',
    'linux/rpm/build-rpm.sh', 'linux/rpm/nudge-element.spec', 'linux/rpm/runtime-libraries.txt',
    'linux/rpm/nudge-element.desktop', 'linux/rpm/nudge-element-settings.desktop', 'linux/rpm/nudge-element',
    'offset_feedback/ResolveOffsetFeedback.csproj')
$sourceFiles += @(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'offset_feedback') -File -Filter '*.cs' |
    ForEach-Object { "offset_feedback/$($_.Name)" })
$sourceFiles += @(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter 'test_*.py' |
    ForEach-Object Name)
Copy-ReleaseFiles $source $sourceFiles

$manifest = [ordered]@{
    version = $Version
    build = $buildNumber
    platform = $runtimeId
    requires = 'Python 3.12 or later with Tcl/Tk'
    runtimes = $runtimeFrameworks
    files = @(Get-ChildItem -LiteralPath $binary -File -Recurse | Sort-Object FullName | ForEach-Object {
        [ordered]@{
            path = [IO.Path]::GetRelativePath($binary, $_.FullName).Replace('\', '/')
            sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    })
}
$manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $binary 'build-manifest.json') -Encoding utf8

function Write-VerifiedArchive([string]$folder) {
    $archivePath = "$folder.zip"
    $folderName = [IO.Path]::GetFileName($folder)
    [IO.Compression.ZipFile]::CreateFromDirectory($folder, $archivePath, [IO.Compression.CompressionLevel]::Optimal, $true)
    $archive = [IO.Compression.ZipFile]::OpenRead($archivePath)
    try {
        $files = @(Get-ChildItem -LiteralPath $folder -File -Force -Recurse)
        if (@($archive.Entries | Where-Object Name).Count -ne $files.Count) {
            throw "Unexpected ZIP contents in $folderName."
        }
        foreach ($file in $files) {
            $relative = [IO.Path]::GetRelativePath($folder, $file.FullName).Replace('\', '/')
            $entry = $archive.GetEntry("$folderName/$relative")
            if ($null -eq $entry) { throw "Missing ZIP entry $relative." }
            $stream = $entry.Open()
            try {
                $hash = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash
                if ($hash -ne (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash) {
                    throw "ZIP entry $relative differs from its source."
                }
            }
            finally { $stream.Dispose() }
        }
    }
    finally { $archive.Dispose() }
}

Write-VerifiedArchive $binary
Write-VerifiedArchive $source

$uninstallFile = Join-Path $stage 'uninstall-files.nsh'
$uninstallCommands = foreach ($file in (Get-ChildItem -LiteralPath $binary -Recurse -File)) {
    $relative = [IO.Path]::GetRelativePath($binary, $file.FullName)
    'Delete "$INSTDIR\{0}"' -f $relative
}
$uninstallCommands += foreach ($folder in (Get-ChildItem -LiteralPath $binary -Recurse -Directory |
        Sort-Object { $_.FullName.Length } -Descending)) {
    $relative = [IO.Path]::GetRelativePath($binary, $folder.FullName)
    'RMDir "$INSTDIR\{0}"' -f $relative
}
$uninstallCommands | Set-Content -LiteralPath $uninstallFile -Encoding utf8
$installer = Join-Path $stage $installerName
$script = Join-Path $PSScriptRoot 'installer/Nudge.nsi'
& $installerCompiler /V2 "/DVersion=$Version" "/DBuildNumber=$buildNumber" "/DPayload=$binary" "/DOutputFile=$installer" "/DUninstallFiles=$uninstallFile" $script
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $installer -PathType Leaf)) {
    throw 'The Windows installer build failed.'
}

$sums = foreach ($file in @("$binaryName.zip", "$sourceName.zip", $installerName)) {
    $hash = (Get-FileHash -LiteralPath (Join-Path $stage $file) -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $file"
}
$sums | Set-Content -LiteralPath (Join-Path $stage 'SHA256SUMS.txt') -Encoding ascii
New-Item -ItemType Directory -Path $OutDirectory -Force | Out-Null
foreach ($file in $outputNames) {
    $target = Join-Path $OutDirectory $file
    [IO.File]::Move((Join-Path $stage $file), $target)
    Write-Output $target
}
