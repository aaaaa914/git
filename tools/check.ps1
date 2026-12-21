[CmdletBinding()]
param(
    [ValidateSet('Debug','Release')]
    [string]$Configuration = 'Release'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $root 'build-host'
$cmake = (Get-Command cmake -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
if (-not $cmake) {
    $vswhere = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (Test-Path -LiteralPath $vswhere) {
        $cmake = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -find 'Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe' | Select-Object -First 1
    }
}
if (-not $cmake) { throw 'CMake not found. Check PATH or Visual Studio C++ tools.' }
$ctest = Join-Path (Split-Path -Parent $cmake) 'ctest.exe'
if (-not (Test-Path -LiteralPath $ctest)) { throw 'CTest not found next to CMake.' }
& $cmake -S $root -B $build -DGEC_STRICT=ON -DGEC_BUILD_DEMOS=ON -DBUILD_TESTING=ON
if ($LASTEXITCODE) { throw 'Configure failed.' }
$cache = Join-Path $build 'CMakeCache.txt'
if (!(Select-String -LiteralPath $cache -Pattern '^CMAKE_CONFIGURATION_TYPES:' -Quiet) -and
    !(Select-String -LiteralPath $cache -Pattern "^CMAKE_BUILD_TYPE:[^=]+=$Configuration$" -Quiet)) {
    & $cmake -S $root -B $build "-DCMAKE_BUILD_TYPE=$Configuration"
    if ($LASTEXITCODE) { throw 'Single-configuration setup failed.' }
}
& $cmake --build $build --config $Configuration
if ($LASTEXITCODE) { throw 'Build failed.' }
Push-Location $build
try {
    & $ctest -C $Configuration --output-on-failure
    if ($LASTEXITCODE) { throw 'Test failed.' }
} finally {
    Pop-Location
}
