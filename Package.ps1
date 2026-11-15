#Requires -Version 7.0
[CmdletBinding()]
param(
    [ValidatePattern('^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$')]
    [string]$Version = '0.1.0-beta',
    [string]$OutDirectory = (Join-Path $PSScriptRoot 'dist'),
    [switch]$SkipRestore
)

$ErrorActionPreference = 'Stop'
$runtimeVersion = '9.0.23'
$runtimeId = 'win-x64'
$project = Join-Path $PSScriptRoot 'offset_feedback/ResolveOffsetFeedback.csproj'
$build = Join-Path $PSScriptRoot ".build/package-$Version"
$artifacts = Join-Path $build 'artifacts'
$packages = Join-Path $build 'packages'
$stage = Join-Path $build ([guid]::NewGuid().ToString('N'))
$env:DOTNET_CLI_HOME = Join-Path $build 'dotnet-home'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_GENERATE_ASPNET_CERTIFICATE = 'false'
$dotnetArgs = @(
    '--runtime', $runtimeId, '--artifacts-path', $artifacts,
    "-p:RuntimeFrameworkVersion=$runtimeVersion", '-p:TargetLatestRuntimePatch=false',
    '-p:TargetPlatformMoniker=Windows%2cVersion=7.0', '-p:TargetPlatformDisplayName=Windows 7.0'
)

$OutDirectory = [IO.Path]::GetFullPath($OutDirectory)
$binaryName = "Panel-Beater-$Version-$runtimeId"
$sourceName = "Panel-Beater-$Version-source"
$outputNames = @("$binaryName.zip", "$sourceName.zip", 'SHA256SUMS.txt')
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
dotnet publish $project @dotnetArgs --no-restore --self-contained true --configuration Release --output $reader '-p:DebugType=None'
if ($LASTEXITCODE -ne 0) { throw 'The self-contained readback helper build failed.' }

$runtimeConfig = Get-Content -LiteralPath (Join-Path $reader 'ResolveOffsetFeedback.runtimeconfig.json') -Raw | ConvertFrom-Json
$runtimeFrameworks = @($runtimeConfig.runtimeOptions.includedFrameworks)
if ($runtimeFrameworks.Count -ne 2 -or @($runtimeFrameworks | Where-Object Version -ne $runtimeVersion).Count) {
    throw "The helper must include both pinned .NET $runtimeVersion runtimes."
}

$notices = Join-Path $binary 'licenses/dotnet'
New-Item -ItemType Directory -Path $notices | Out-Null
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
    'README.md', 'LICENSE', 'CHANGELOG.md', 'THIRD_PARTY_NOTICES.md', 'Run-Panel-Beater.cmd',
    'eclipse_probe.py', 'element_display.py', 'element_focus.py', 'element_hid.py',
    'element_idle.py', 'element_layout.py', 'element_readout.py', 'element_resolve.py',
    'element_settings.py', 'element_value_map.py', 'element_workers.py', 'element_workflow.py',
    'mf_offset.py', 'tangent_native.py'
)
$sourceFiles += @(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'docs') -File -Filter '*.md' |
    ForEach-Object { "docs/$($_.Name)" })
$sourceFiles += @('docs/panel-beater-controls.png', 'docs/panel-beater-controls.svg')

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
    'offset_feedback/OffsetReader.cs', 'offset_feedback/Program.cs', 'offset_feedback/ResolveOffsetFeedback.csproj')
$sourceFiles += @(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter 'test_*.py' |
    ForEach-Object Name)
Copy-ReleaseFiles $source $sourceFiles

$manifest = [ordered]@{
    version = $Version
    platform = $runtimeId
    requires = 'Python 3.12 or later'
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
$sums = foreach ($file in @("$binaryName.zip", "$sourceName.zip")) {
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
