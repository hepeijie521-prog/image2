# Deploy SKILL.md, references/ and scripts/ from this repo to the workbuddy skill dir.
# Never touches config.json in the target. Messages are ASCII on purpose (PowerShell 5.1 reads BOM-less UTF-8 as ANSI).
#
# Usage:
#   .\tools\deploy.ps1 -Target <workbuddy skill dir> [-DryRun]
#   or set env var BRIGHT_IMAGE_SKILL_DIR once and run .\tools\deploy.ps1
[CmdletBinding()]
param(
    [string]$Target = $env:BRIGHT_IMAGE_SKILL_DIR,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

if (-not $Target) { throw 'Target not set. Pass -Target or set BRIGHT_IMAGE_SKILL_DIR.' }
if (-not (Test-Path -LiteralPath $Target -PathType Container)) { throw ('Target dir not found: {0}' -f $Target) }

$files = @('SKILL.md', 'references\user-guide.md', 'scripts\gen_image.py')
$cfg = Join-Path $Target 'config.json'
$cfgBefore = 'MISSING'
if (Test-Path -LiteralPath $cfg) { $cfgBefore = (Get-FileHash -LiteralPath $cfg -Algorithm SHA256).Hash }

foreach ($f in $files) {
    $src = Join-Path $root $f
    $dst = Join-Path $Target $f
    if (-not (Test-Path -LiteralPath $src)) { throw ('Source missing: {0}' -f $f) }
    $srcHash = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash
    $same = $false
    if (Test-Path -LiteralPath $dst) { $same = ((Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash -eq $srcHash) }
    if ($DryRun) {
        if ($same) { ('[dry-run] {0}: unchanged' -f $f) } else { ('[dry-run] {0}: would copy' -f $f) }
        continue
    }
    if ($same) { ('{0}: unchanged' -f $f); continue }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
    Copy-Item -LiteralPath $src -Destination $dst -Force
    $dstHash = (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash
    if ($dstHash -ne $srcHash) { throw ('Hash mismatch after copy: {0}' -f $f) }
    ('{0}: copied' -f $f)
}

$cfgAfter = 'MISSING'
if (Test-Path -LiteralPath $cfg) { $cfgAfter = (Get-FileHash -LiteralPath $cfg -Algorithm SHA256).Hash }
if ($cfgBefore -ne $cfgAfter) { throw 'config.json in target changed during deploy. Stop and investigate.' }
'config.json in target: untouched'
if ($DryRun) { 'dry-run finished, nothing was written' } else { 'deploy finished' }
