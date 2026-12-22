[CmdletBinding()]
param(
    [ValidatePattern('^COM[1-9][0-9]*$')][string]$Port,
    [ValidateRange(1,4000000)][int]$Baud = 115200,
    [ValidateRange(1,3600)][int]$Seconds = 5,
    [string]$Send = '',
    [string]$SendFile,
    [ValidateRange(0,1048576)][int]$Chunk = 0,
    [ValidateRange(0,60000)][int]$ChunkDelayMs = 0,
    [string]$LogFile,
    [switch]$SelfTest
)
# Captures bytes from a serial port without installing anything.
#   .\tools\serial-capture.ps1 -Port COM3 -Seconds 8
#   .\tools\serial-capture.ps1 -Port COM3 -Send '\r' -Seconds 3 -LogFile reply.bin
#   .\tools\serial-capture.ps1 -Port COM3 -SendFile survey.sh -Chunk 64 -ChunkDelayMs 80 -Seconds 20
#   .\tools\serial-capture.ps1 -SelfTest
# -Send accepts \r \n \t \\ and \xNN escapes. Other text goes out as UTF-8. -SendFile sends a text
# file with line feeds as newlines, optionally in chunks with a pause.
# Use an already configured 8N1 port without flow control. Do not reconfigure
# lines, flush unread bytes or send text by default. Verify ownership first.
# Exit codes: 0 bytes received, 3 nothing received, 2 bad parameters or port settings, 1 port not
# opened. With -SelfTest: 0 passed, 1 failed.
$ErrorActionPreference = 'Stop'

function ConvertTo-Bytes([string]$Text) {
    $bytes = New-Object System.Collections.Generic.List[byte]
    $escapes = @{ 'r' = 13; 'n' = 10; 't' = 9; '\' = 92 }
    for ($i = 0; $i -lt $Text.Length; $i++) {
        $next = if ($i + 1 -lt $Text.Length) { $Text[$i + 1] } else { [char]0 }
        if ($Text[$i] -ne '\' -or $next -eq [char]0) {
            $start = $i
            while ($i + 1 -lt $Text.Length -and $Text[$i + 1] -ne '\') { $i++ }
            $bytes.AddRange([Text.Encoding]::UTF8.GetBytes($Text.Substring($start, $i - $start + 1)))
        } elseif ($next -eq 'x' -and $i + 3 -lt $Text.Length -and $Text.Substring($i + 2, 2) -match '^[0-9a-fA-F]{2}$') {
            $bytes.Add([Convert]::ToByte($Text.Substring($i + 2, 2), 16))
            $i += 3
        } elseif ($escapes.ContainsKey([string]$next)) {
            $bytes.Add([byte]$escapes[[string]$next])
            $i++
        } else {
            throw "Unknown escape '$($Text.Substring($i, [Math]::Min(2, $Text.Length - $i)))'. Use \r \n \t \\ or \xNN."
        }
    }
    return ,$bytes.ToArray()
}

if (!('GecSerial' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

public static class GecSerial
{
    [StructLayout(LayoutKind.Sequential)]
    public struct DCB
    {
        public uint DCBlength, BaudRate, Flags;
        public ushort wReserved, XonLim, XoffLim;
        public byte ByteSize, Parity, StopBits;
        public sbyte XonChar, XoffChar, ErrorChar, EofChar, EvtChar;
        public ushort wReserved1;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct COMMTIMEOUTS
    {
        public uint ReadIntervalTimeout, ReadTotalTimeoutMultiplier, ReadTotalTimeoutConstant;
        public uint WriteTotalTimeoutMultiplier, WriteTotalTimeoutConstant;
    }

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern SafeFileHandle CreateFile(string name, uint access, uint share, IntPtr security,
        uint disposition, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool GetCommState(SafeFileHandle handle, ref DCB dcb);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool SetCommTimeouts(SafeFileHandle handle, ref COMMTIMEOUTS timeouts);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool ReadFile(SafeFileHandle handle, byte[] buffer, uint count, out uint read, IntPtr overlapped);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool WriteFile(SafeFileHandle handle, byte[] buffer, uint count, out uint written, IntPtr overlapped);
}
'@
}

if ($SelfTest) {
    $state = New-Object 'GecSerial+DCB'
    if ([Runtime.InteropServices.Marshal]::SizeOf($state) -ne 28) { throw 'Unexpected DCB layout.' }
    # Decoding rules of -Send, checked without opening a port.
    $cases = @(
        'ab=61 62'
        'a\r\nb=61 0d 0a 62'
        '\x1b[2J=1b 5b 32 4a'
        'C:\\dir=43 3a 5c 64 69 72'
        'a\=61 5c'
        ([string][char]0x4E2D) + '=e4 b8 ad'
        ([char]::ConvertFromUtf32(0x1F680)) + '=f0 9f 9a 80'
    )
    $bad = 0
    foreach ($case in $cases) {
        $pattern, $expected = $case.Split([char]'=', 2)
        try { $got = ((ConvertTo-Bytes $pattern) | ForEach-Object { $_.ToString('x2') }) -join ' ' }
        catch { $got = 'rejected' }
        if ($got -ne $expected) { Write-Output "[FAIL] escapes: '$pattern' gave $got, expected $expected."; $bad += 1 }
    }
    foreach ($pattern in '\xZZ', '\x4', '\q') {
        $rejected = $false
        try { [void](ConvertTo-Bytes $pattern) } catch { $rejected = $true }
        if (-not $rejected) { Write-Output "[FAIL] escapes: '$pattern' was accepted."; $bad += 1 }
    }
    if ($bad) { exit 1 }
    Write-Output "[PASS] escapes: $($cases.Count) patterns decoded, 3 rejected."
    exit 0
}

if (!$Port -or ($Send -and $SendFile) -or ($LogFile -and (Test-Path -LiteralPath $LogFile))) {
    Write-Output '[FAIL] Specify -Port, only one send source, and a new log path.'
    exit 2
}
$out = [byte[]]@()
try {
    if ($Send -ne '') { $out = ConvertTo-Bytes $Send }
    if ($SendFile) {
        if (-not (Test-Path -LiteralPath $SendFile -PathType Leaf)) { throw "File not found: $SendFile" }
        # Carriage returns in the file are dropped: a line feed is the console newline.
        $stream = New-Object System.IO.MemoryStream
        foreach ($byte in [IO.File]::ReadAllBytes([IO.Path]::GetFullPath($SendFile))) {
            if ($byte -ne 13) { $stream.WriteByte($byte) }
        }
        $out = $stream.ToArray()
        $stream.Dispose()
    }
} catch {
    Write-Output "[FAIL] send: $($_.Exception.Message)"
    exit 2
}
if ($out.Length) {
    $longest = 0
    $line = 0
    foreach ($byte in $out) {
        if ($byte -eq 10) { $line = 0 } else { $line += 1 }
        if ($line -gt $longest) { $longest = $line }
    }
    if ($longest -gt 4095) {
        Write-Output "[WARN] send: the longest line is $longest bytes. The Linux console drops the rest of a line past 4095 bytes."
    }
}


function Win32Error {
    return [Runtime.InteropServices.Marshal]::GetLastWin32Error()
}

function WriteFully($Handle, [byte[]]$Data) {
    # Some CH340 drivers report success but write nothing. Retry such bytes a few times.
    # Returns the number of bytes written.
    $offset = 0
    $retries = 0
    while ($offset -lt $Data.Length -and $retries -lt 5) {
        $rest = [byte[]]($Data[$offset..($Data.Length - 1)])
        $written = [uint32]0
        if (-not [GecSerial]::WriteFile($Handle, $rest, [uint32]$rest.Length, [ref]$written, [IntPtr]::Zero)) { break }
        if ($written -eq 0) { $retries += 1 } else { $retries = 0 }
        $offset += [int]$written
        if ($written -eq 0 -and $retries -lt 5) { Start-Sleep -Milliseconds 20 }
    }
    return $offset
}

$access = if ($out.Length) { [uint32]3221225472 } else { [uint32]2147483648 }
$handle = [GecSerial]::CreateFile("\\.\$Port", $access, 0, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
if ($handle.IsInvalid) {
    $code = Win32Error
    Write-Output "[FAIL] open: $Port refused, Win32 error $code. Another program may hold the port, or the adapter is not connected."
    exit 1
}
try {
    $dcb = New-Object 'GecSerial+DCB'
    $dcb.DCBlength = 28
    if (-not [GecSerial]::GetCommState($handle, [ref]$dcb)) {
        Write-Output "[FAIL] state: GetCommState failed, Win32 error $(Win32Error)."
        exit 1
    }
    Write-Output "[INFO] port: $($dcb.BaudRate) baud, $($dcb.ByteSize) data bits, parity $($dcb.Parity), stop bits $($dcb.StopBits)."
    if ($dcb.BaudRate -ne [uint32]$Baud -or $dcb.ByteSize -ne 8 -or $dcb.Parity -ne 0 -or
        $dcb.StopBits -ne 0 -or ($dcb.Flags -band 0x30c) -or ($dcb.Flags -band 0x30) -eq 0x20 -or
        ($dcb.Flags -band 0x3000) -ge 0x2000) {
        Write-Output "[FAIL] Expected $Baud 8N1 with flow control disabled. No bytes sent."
        exit 2
    }
    $timeouts = New-Object 'GecSerial+COMMTIMEOUTS'
    $timeouts.ReadIntervalTimeout = [uint32]::MaxValue
    $timeouts.WriteTotalTimeoutConstant = 2000
    if (-not [GecSerial]::SetCommTimeouts($handle, [ref]$timeouts)) {
        Write-Output "[FAIL] timeouts: SetCommTimeouts failed, Win32 error $(Win32Error)."
        exit 2
    }

    if ($out.Length) {
        $step = if ($Chunk -gt 0) { $Chunk } else { $out.Length }
        $writtenTotal = 0
        for ($i = 0; $i -lt $out.Length; $i += $step) {
            $piece = [byte[]]($out[$i..([Math]::Min($i + $step, $out.Length) - 1)])
            $written = WriteFully $handle $piece
            $writtenTotal += $written
            if ($written -lt $piece.Length) {
                Write-Output "[FAIL] send stopped after $writtenTotal of $($out.Length) byte(s)."
                exit 1
            }
            if ($ChunkDelayMs -gt 0 -and $i + $step -lt $out.Length) { Start-Sleep -Milliseconds $ChunkDelayMs }
        }
        Write-Output "[INFO] sent $writtenTotal byte(s)."
    }

    $stream = New-Object System.IO.MemoryStream
    $buffer = New-Object byte[] 4096
    $clock = [Diagnostics.Stopwatch]::StartNew()
    while ($clock.Elapsed.TotalSeconds -lt $Seconds) {
        $read = [uint32]0
        if (-not [GecSerial]::ReadFile($handle, $buffer, [uint32]$buffer.Length, [ref]$read, [IntPtr]::Zero)) {
            Write-Output "[FAIL] read error $(Win32Error)."
            exit 1
        }
        if ($read -gt 0) {
            $stream.Write($buffer, 0, [int]$read)
        } else {
            Start-Sleep -Milliseconds 15
        }
    }
} finally {
    $handle.Close()
}

$bytes = $stream.ToArray()
Write-Output "[INFO] received $($bytes.Length) byte(s) in $Seconds s."
if ($LogFile) {
    $log = [IO.File]::Open([IO.Path]::GetFullPath($LogFile), [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
    try { $log.Write($bytes, 0, $bytes.Length) } finally { $log.Dispose() }
    Write-Output "[INFO] raw bytes written to the log file."
}
if ($bytes.Length -eq 0) {
    Write-Output '[INFO] No bytes received. Check console ownership before further actions.'
    exit 3
}

# ANSI escape sequences and carriage returns are removed from the displayed text only.
$text = [Text.Encoding]::UTF8.GetString($bytes)
$text = $text -replace '\x1b\[[0-9;?]*[ -/]*[@-~]', ''
$text = ($text -replace "`r", '') -replace '[^\x09\x0A\x20-\x7E]', '.'
Write-Output '--- text, non-printables shown as . ---'
Write-Output $text.TrimEnd([char]10)
exit 0
