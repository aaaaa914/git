[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Share)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$shareRoot = (Resolve-Path -LiteralPath $Share).Path
$rev = & git -C $root rev-parse --short=12 HEAD
if ($LASTEXITCODE) { throw 'Commit the source before exporting it.' }
$dest = Join-Path $shareRoot "gec-$rev"
if (Test-Path -LiteralPath $dest) { throw "Export already exists: $dest" }
New-Item -ItemType Directory -Path $dest | Out-Null
$archive = Join-Path $root "build-$rev.tar"
if (Test-Path -LiteralPath $archive) { throw "Archive already exists: $archive" }
& git -C $root archive --format=tar "--output=$archive" $rev
if ($LASTEXITCODE) { throw 'Source export failed.' }
& tar.exe -xf $archive -C $dest
if ($LASTEXITCODE) { throw "Could not unpack $archive" }
Remove-Item -LiteralPath $archive
Write-Output "Exported $rev to $dest"
Write-Output "Guest: cd /mnt/hgfs/share/gec-$rev && sh tools/course-check.sh"
