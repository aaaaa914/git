[CmdletBinding()]
param(
    [string]$Installer,
    [string]$Vmx,
    [string]$Share,
    [string]$Sha256
)
# Read-only inventory of the Windows host. Mirrors docs/SETUP.md steps 1 and 2.
#   .\tools\host-preflight.ps1
#   .\tools\host-preflight.ps1 -Installer <Workstation installer> -Vmx <course .vmx> -Share <folder> -Sha256 <expected hash>
# Exit code 1 means at least one FAIL line. Nothing is installed or changed.
$ErrorActionPreference = 'Stop'
$script:fails = 0
$script:warns = 0

function Report([string]$Level, [string]$Name, [string]$Detail) {
    Write-Output ('[{0}] {1}: {2}' -f $Level, $Name, $Detail)
    if ($Level -eq 'FAIL') { $script:fails += 1 }
    if ($Level -eq 'WARN') { $script:warns += 1 }
}

function FreeGiB([string]$Path) {
    $root = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Path))
    $disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($root.TrimEnd('\'))'" | Select-Object -First 1
    if ($disk) { [math]::Round($disk.FreeSpace / 1GB, 1) } else { $null }
}

# The first release with the VMSA-2025-0004 fixes.
$baseline = [version]'17.6.2'
function VersionVerdict([string]$Name, [string]$Text) {
    if ($Text -match '(\d+(\.\d+)*)') { $version = [version]$Matches[1] } else { $version = $null }
    if ($null -eq $version) {
        Report WARN $Name "Unrecognized version '$Text'. Compare it with the Broadcom release notes."
    } elseif ($version -lt $baseline) {
        Report WARN $Name "$Text predates 17.6.2 and is affected by VMSA-2025-0004. Prefer the current release."
    } else {
        Report PASS $Name "$Text includes the VMSA-2025-0004 fixes."
    }
}

function Setting($Map, [string]$Name) {
    if ($Map.ContainsKey($Name)) { $Map[$Name] } else { '' }
}

function Read-Vmx([string]$Path) {
    $map = @{}
    # The course file is GBK. Default keeps non-ASCII folder names readable.
    foreach ($line in [IO.File]::ReadAllLines($Path, [Text.Encoding]::Default)) {
        if ($line -match '^\s*([^#=\s][^=]*?)\s*=\s*"(.*)"\s*$') { $map[$Matches[1].ToLower()] = $Matches[2] }
    }
    $map
}

$os = Get-CimInstance Win32_OperatingSystem
$system = Get-CimInstance Win32_ComputerSystem
$processors = @(Get-CimInstance Win32_Processor)
$totalGiB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
$freeGiB = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
$build = [Environment]::OSVersion.Version.Build
Report INFO os "$($os.Caption) $([Environment]::OSVersion.Version), $($os.OSArchitecture), RAM $totalGiB GiB with $freeGiB GiB free"
if ($os.OSArchitecture -notmatch '64') {
    Report FAIL os 'A 64-bit Windows is required.'
} elseif ($build -lt 17763) {
    Report FAIL os 'Windows 10 version 1809 (build 17763) or later is required.'
} else {
    Report PASS os '64-bit Windows 10 version 1809 or later.'
}
if ($totalGiB -lt 4) {
    Report FAIL memory 'The course image needs a host with at least 4 GiB RAM.'
} elseif ($totalGiB -lt 8) {
    Report WARN memory "Only $totalGiB GiB RAM. Close other programs before starting the 2 GiB guest."
} else {
    Report PASS memory "$totalGiB GiB RAM."
}
if ($system.HypervisorPresent) {
    Report INFO virtualization 'A hypervisor is running (Hyper-V, VBS or WSL2). Workstation then uses Host VBS mode: it works, with slower graphics and disk.'
} elseif ($processors | Where-Object { $_.VirtualizationFirmwareEnabled }) {
    Report PASS virtualization 'Intel VT-x or AMD-V is enabled in firmware.'
} else {
    Report FAIL virtualization 'Intel VT-x or AMD-V is not enabled. Turn it on in the firmware setup, then run again.'
}
Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object {
    Report INFO disk "$($_.DeviceID) $([math]::Round($_.FreeSpace / 1GB, 1)) GiB free of $([math]::Round($_.Size / 1GB, 1)) GiB"
}

$workstation = $null
foreach ($key in 'HKLM:\SOFTWARE\WOW6432Node\VMware, Inc.\VMware Workstation', 'HKLM:\SOFTWARE\VMware, Inc.\VMware Workstation') {
    if (Test-Path -LiteralPath $key) { $workstation = Get-ItemProperty -LiteralPath $key; break }
}
if ($workstation) {
    $path = [string]$workstation.InstallPath
    Report PASS workstation "Version $($workstation.ProductVersion) is installed at $path"
    if (Test-Path -LiteralPath (Join-Path $path 'vmrun.exe')) {
        Report PASS workstation 'vmrun.exe is present.'
    } else {
        Report WARN workstation 'vmrun.exe is missing from the install folder.'
    }
    $service = Get-CimInstance Win32_Service -Filter "Name='VMAuthdService'" | Select-Object -First 1
    if ($service) {
        Report INFO workstation "Authorization service is $($service.State), start mode $($service.StartMode)."
    } else {
        Report WARN workstation 'The VMware Authorization Service is not registered. Repair the installation.'
    }
    VersionVerdict workstation ([string]$workstation.ProductVersion)
} elseif ($Installer) {
    Report WARN workstation 'Not installed yet. Verify the installer below, then follow docs/SETUP.md step 2.'
} else {
    Report FAIL workstation 'Not installed. Follow docs/SETUP.md step 2.'
}

if ($Installer) {
    if (-not (Test-Path -LiteralPath $Installer -PathType Leaf)) {
        Report FAIL installer "Not found: $Installer"
    } else {
        $exe = (Resolve-Path -LiteralPath $Installer).Path
        $item = Get-Item -LiteralPath $exe
        $hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLower()
        $signature = Get-AuthenticodeSignature -LiteralPath $exe
        $signer = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { 'none' }
        Report INFO installer "$($item.Name), $([math]::Round($item.Length / 1MB, 1)) MiB, file version $($item.VersionInfo.FileVersion), SHA-256 $hash"
        if ($Sha256) {
            if ($hash -eq $Sha256.ToLower()) {
                Report PASS installer 'The file matches the expected SHA-256.'
            } else {
                Report FAIL installer "The file does not match the expected SHA-256 $Sha256."
            }
        }
        if ($signature.Status -eq 'Valid' -and $signer -match 'CN=Broadcom Inc\b|VMware, Inc') {
            Report PASS installer "Authenticode signature is valid. Signer: $signer"
        } else {
            Report FAIL installer "Signature status is $($signature.Status), signer $signer. Do not run this file; take the installer from Broadcom."
        }
        VersionVerdict installer $item.VersionInfo.FileVersion
    }
}

if ($Vmx) {
    if (-not (Test-Path -LiteralPath $Vmx -PathType Leaf)) {
        Report FAIL vm "Not found: $Vmx"
    } else {
        $vmxPath = (Resolve-Path -LiteralPath $Vmx).Path
        $folder = Split-Path -Parent $vmxPath
        $settings = Read-Vmx $vmxPath
        $memMiB = 0
        [void][int]::TryParse((Setting $settings 'memsize'), [ref]$memMiB)
        Report INFO vm "$(Setting $settings 'displayname'), virtual hardware v$(Setting $settings 'virtualhw.version'), $memMiB MiB RAM, $(Setting $settings 'numvcpus') vCPU"
        if ((Setting $settings 'ethernet0.startConnected') -eq 'FALSE') {
            Report PASS vm 'The network adapter starts disconnected, which keeps the preset account offline.'
        } else {
            Report WARN vm 'The network adapter starts connected. Disconnect it until the old guest system is updated on purpose.'
        }
        $hostPath = Setting $settings 'sharedfolder0.hostpath'
        if ($hostPath) {
            if (Test-Path -LiteralPath $hostPath -PathType Container) {
                Report PASS vm "Shared folder '$(Setting $settings 'sharedfolder0.guestname')' points to an existing folder."
            } else {
                Report WARN vm "The shared folder $hostPath does not exist on this host."
            }
            if ((Setting $settings 'sharedfolder0.expiration') -ne 'never') {
                Report WARN vm 'The shared folder is not set to Always enabled.'
            }
        } else {
            Report WARN vm 'No shared folder is configured. Map one dedicated folder, never a home directory.'
        }
        $descriptor = Setting $settings 'scsi0:0.filename'
        if (-not $descriptor) {
            Report WARN vm 'No SCSI 0:0 disk is configured.'
        } elseif (-not (Test-Path -LiteralPath (Join-Path $folder $descriptor))) {
            Report FAIL vm "Disk descriptor $descriptor is missing."
        } else {
            $missing = @()
            $count = 0
            $gib = 0.0
            foreach ($line in [IO.File]::ReadAllLines((Join-Path $folder $descriptor), [Text.Encoding]::Default)) {
                if ($line -match '^\s*RW\s+\d+\s+\S+\s+"([^"]+)"') {
                    $count += 1
                    $extent = if ([IO.Path]::IsPathRooted($Matches[1])) { $Matches[1] } else { Join-Path $folder $Matches[1] }
                    if (Test-Path -LiteralPath $extent -PathType Leaf) { $gib += (Get-Item -LiteralPath $extent).Length / 1GB }
                    else { $missing += $Matches[1] }
                }
            }
            if ($missing.Count) {
                Report FAIL vm "Missing disk files: $($missing -join ', ')"
            } elseif ($count) {
                Report PASS vm "All $count disk files are present, $([math]::Round($gib, 1)) GiB on disk."
            } else {
                Report WARN vm 'No disk extents were found in the descriptor.'
            }
        }
        $locks = @(Get-ChildItem -LiteralPath $folder -Directory -Filter '*.lck' -ErrorAction SilentlyContinue)
        if ($locks.Count) {
            Report WARN vm "$($locks.Count) lock folder(s) exist. The VM is running or was not closed cleanly."
        } else {
            Report PASS vm 'No lock folders. The VM is not running.'
        }
        $needed = [math]::Round($memMiB / 1024 + 1, 1)
        if ($freeGiB -lt $needed) {
            Report WARN memory "The guest needs about $needed GiB free. Only $freeGiB GiB are free now."
        }
        $vmFree = FreeGiB $vmxPath
        if ($null -ne $vmFree -and $vmFree -lt 10) {
            Report WARN disk 'Less than 10 GiB free on the VM drive. Snapshots and suspend files need room.'
        }
    }
}

$git = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($git) {
    Report INFO tools "git: $(& $git.Source --version)"
} else {
    Report WARN tools 'git is not on PATH.'
}
$uninstall = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
$code = Get-ItemProperty $uninstall -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -eq 'Microsoft Visual Studio Code' } | Select-Object -First 1
if ($code) {
    Report INFO tools "VS Code $($code.DisplayVersion)."
} else {
    Report WARN tools 'VS Code is not listed in the installed programs.'
}
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$cmake = Get-Command cmake -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($cmake) {
    $cmakePath = $cmake.Source
} elseif (Test-Path -LiteralPath $vswhere) {
    $cmakePath = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 `
        -find 'Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe' | Select-Object -First 1
} else {
    $cmakePath = $null
}
if ($cmakePath) {
    Report INFO tools "CMake and the MSVC toolchain are available for the host tests: $cmakePath"
} else {
    Report INFO tools 'No CMake or Visual Studio C++ tools. The host tests need them, the course VM does not.'
}

if ($Share) {
    if (Test-Path -LiteralPath $Share -PathType Container) {
        Report INFO share "$Share exists and can be mapped as the shared folder."
    } else {
        Report FAIL share "The shared folder $Share does not exist."
    }
}

Write-Output "$script:fails failed, $script:warns warnings. Lines may contain local paths and names. Remove them before committing any record."
if ($script:fails -gt 0) { exit 1 }
exit 0
