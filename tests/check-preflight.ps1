# These cases check the reported share state even on runners without Workstation.
$ErrorActionPreference = 'Stop'
$preflight = Join-Path (Split-Path -Parent $PSScriptRoot) 'tools\host-preflight.ps1'
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('gec share ' + [guid]::NewGuid().ToString('N'))
$vmx = Join-Path $tmp 'sample.vmx'
$folder = Join-Path $tmp 'source'
New-Item -ItemType Directory -Path $folder -Force | Out-Null
try {
    $settings = @(
        'sharedFolder0.present = "TRUE"'
        'sharedFolder0.enabled = "TRUE"'
        'sharedFolder0.expiration = "never"'
        'sharedFolder0.hostPath = "' + $folder + '"'
    )
    $settings + 'isolation.tools.hgfs.disable = "TRUE"' | Set-Content -LiteralPath $vmx -Encoding UTF8
    $result = powershell -NoProfile -File $preflight -Vmx $vmx -Share (Join-Path $tmp 'missing')
    if ($LASTEXITCODE -ne 1 -or !($result -match '^\[FAIL\] share: .*does not exist')) {
        throw 'Missing export directory was not reported.'
    }
    if (!($result -match '^\[WARN\] vm: HGFS') -or ($result -match '^\[PASS\] vm: Share 0')) {
        throw 'Disabled HGFS was not detected.'
    }
    $settings + 'isolation.tools.hgfs.disable = "FALSE"' | Set-Content -LiteralPath $vmx -Encoding UTF8
    $result = powershell -NoProfile -File $preflight -Vmx $vmx -Share $tmp
    if ($LASTEXITCODE -ne 1 -or !($result -match '^\[FAIL\] share: .*differs from share 0')) {
        throw 'Mismatched export paths were not reported.'
    }
    $result = powershell -NoProfile -File $preflight -Vmx $vmx -Share $folder
    if (!($result -match '^\[PASS\] vm: Share 0') -or ($result -match '^\[FAIL\] share:')) {
        throw 'Matching export path was not accepted.'
    }
    Write-Output 'Host preflight share checks passed.'
} finally {
    Remove-Item -LiteralPath $vmx -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $folder
    Remove-Item -LiteralPath $tmp
}
exit 0
