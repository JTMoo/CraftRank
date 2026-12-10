<#
.SYNOPSIS
  Installs the CraftRank addon into a World of Warcraft client folder (Windows).

.DESCRIPTION
  Plain script, no network access, no telemetry, no elevation unless you start it as administrator.
  It finds your WoW folders, lets you pick the client (WoW Forever is preselected), and copies the
  "CraftRank" folder that sits next to this script into <client>\Interface\AddOns\CraftRank.
  An existing CraftRank folder is kept as CraftRank.bak (one step). WTF and saved variables are
  never touched.

  Normally started by "Install CraftRank (Windows).bat". Options for scripted or test use:
    -WowDir <path>   WoW folder (or a client folder) to use instead of searching (env: CRAFTRANK_WOW_DIR)
    -Client <name>   client subfolder to use, e.g. _forever_ (env: CRAFTRANK_CLIENT)
    -Source <path>   the CraftRank addon folder to copy (default: next to this script)
    -Yes             no questions, no pause at the end (an unclear choice is an error)
    -NoPause         do not wait for a key at the end
#>
[CmdletBinding()]
param(
    [string]$WowDir = $env:CRAFTRANK_WOW_DIR,
    [string]$Client = $env:CRAFTRANK_CLIENT,
    [string]$Source = (Join-Path $PSScriptRoot 'CraftRank'),
    [switch]$Yes,
    [switch]$NoPause
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
$script:ExitCode = 1

# Client folder names WoW uses, with a label. WoW Forever lives in "_forever_" (its beta used "_classic_beta_").
$script:KnownClients = @{
    '_forever_'      = 'WoW Forever'
    '_classic_beta_' = 'WoW Forever beta'
    '_retail_'       = 'Retail'
    '_classic_'      = 'Classic'
    '_classic_era_'  = 'Classic Era'
    '_ptr_'          = 'Public Test Realm'
    '_xptr_'         = 'Public Test Realm 2'
}
# Preselected when found, best first.
$script:ForeverNames = @('_forever_', '_classic_beta_')

function Say([string]$Text, [string]$Color) {
    if ($Color) { Write-Host $Text -ForegroundColor $Color } else { Write-Host $Text }
}

function Stop-Install([string]$Message, [int]$Code) {
    $script:ExitCode = $Code
    throw $Message
}

function Wait-Close {
    if ($Yes -or $NoPause) { return }
    Say ''
    try {
        Write-Host 'Press any key to close this window...'
        $null = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')
    } catch {
        $null = Read-Host 'Press Enter to close this window'
    }
}

# Strip quotes and spaces from a pasted or dragged path and resolve it to a folder.
function ConvertTo-FolderPath([string]$Text) {
    if (-not $Text) { return $null }
    $p = [Environment]::ExpandEnvironmentVariables($Text.Trim().Trim('"').Trim("'").Trim())
    if (-not $p) { return $null }
    if (Test-Path -LiteralPath $p -PathType Leaf) { $p = Split-Path -Parent $p }
    if (-not (Test-Path -LiteralPath $p -PathType Container)) { return $null }
    $p = (Resolve-Path -LiteralPath $p).ProviderPath.TrimEnd('\', '/')
    # Someone pasted ...\Interface\AddOns or ...\Interface: go up to the client folder.
    $leaf = Split-Path -Leaf $p
    if ($leaf -eq 'AddOns' -and (Split-Path -Leaf (Split-Path -Parent $p)) -eq 'Interface') {
        $p = Split-Path -Parent (Split-Path -Parent $p)
    } elseif ($leaf -eq 'Interface') {
        $p = Split-Path -Parent $p
    }
    return $p
}

# A folder looks like a WoW client when it holds a Wow*.exe, an Interface folder or a WTF folder.
function Test-ClientFolder([string]$Path) {
    if (Test-Path -LiteralPath (Join-Path $Path 'Interface') -PathType Container) { return $true }
    if (Test-Path -LiteralPath (Join-Path $Path 'WTF') -PathType Container) { return $true }
    $exe = @(Get-ChildItem -LiteralPath $Path -Filter 'Wow*.exe' -File -ErrorAction SilentlyContinue)
    return ($exe.Count -gt 0)
}

# The client folders in (or at) a WoW folder.
function Get-WowClients([string]$Root) {
    $found = New-Object System.Collections.ArrayList
    if (Test-ClientFolder $Root) { [void]$found.Add($Root) }
    foreach ($d in @(Get-ChildItem -LiteralPath $Root -Directory -ErrorAction SilentlyContinue)) {
        if ($script:KnownClients.ContainsKey($d.Name.ToLowerInvariant()) -or (Test-ClientFolder $d.FullName)) {
            [void]$found.Add($d.FullName)
        }
    }
    return , @($found.ToArray())
}

# Likely WoW folders: default places, every drive, and the paths Blizzard writes to the registry.
function Get-WowRoots {
    $cand = New-Object System.Collections.ArrayList
    foreach ($v in @($env:ProgramFiles, ${env:ProgramFiles(x86)})) {
        if ($v) { [void]$cand.Add((Join-Path $v 'World of Warcraft')) }
    }
    [void]$cand.Add('C:\Program Files (x86)\World of Warcraft')
    [void]$cand.Add('C:\Program Files\World of Warcraft')
    foreach ($drive in @(Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
        $r = $drive.Root
        foreach ($sub in @('World of Warcraft', 'Games\World of Warcraft', 'Program Files (x86)\World of Warcraft', 'Program Files\World of Warcraft')) {
            [void]$cand.Add((Join-Path $r $sub))
        }
    }
    if ([Environment]::OSVersion.Platform -eq 'Win32NT') {
        $keys = @(
            @('HKLM:\SOFTWARE\WOW6432Node\Blizzard Entertainment\World of Warcraft', 'InstallPath'),
            @('HKLM:\SOFTWARE\Blizzard Entertainment\World of Warcraft', 'InstallPath'),
            @('HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\World of Warcraft', 'InstallLocation'),
            @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\World of Warcraft', 'InstallLocation'),
            @('HKCU:\SOFTWARE\Blizzard Entertainment\World of Warcraft', 'InstallPath')
        )
        foreach ($k in $keys) {
            try {
                $val = (Get-ItemProperty -LiteralPath $k[0] -ErrorAction Stop).($k[1])
                if ($val) { [void]$cand.Add($val) }
            } catch { }  # key not there: fine
        }
    }
    $roots = New-Object System.Collections.ArrayList
    $seen = @{}
    foreach ($c in $cand) {
        $p = ConvertTo-FolderPath $c
        if (-not $p) { continue }
        # The registry points at a client folder like ...\_retail_: use its parent as the WoW folder.
        $leaf = Split-Path -Leaf $p
        if ($leaf -match '^_.*_$' -and $script:KnownClients.ContainsKey($leaf.ToLowerInvariant())) {
            $p = Split-Path -Parent $p
        }
        $key = $p.ToLowerInvariant()
        if (-not $seen.ContainsKey($key)) { $seen[$key] = $true; [void]$roots.Add($p) }
    }
    return , @($roots.ToArray())
}

function Get-ClientLabel([string]$ClientPath) {
    $name = (Split-Path -Leaf $ClientPath).ToLowerInvariant()
    if ($script:KnownClients.ContainsKey($name)) { return $script:KnownClients[$name] }
    return 'other client'
}

function Get-TocVersion([string]$Folder) {
    $toc = Join-Path $Folder 'CraftRank.toc'
    if (-not (Test-Path -LiteralPath $toc -PathType Leaf)) { return $null }
    foreach ($line in @(Get-Content -LiteralPath $toc -ErrorAction SilentlyContinue)) {
        if ($line -match '^##\s*Version:\s*(.+?)\s*$') { return $Matches[1] }
    }
    return '?'
}

function Test-WowRunning {
    $p = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like 'Wow*' })
    return ($p.Count -gt 0)
}

# Pick one client from the list (or the one named with -Client).
function Select-WowClient([string[]]$Clients) {
    if ($Client) {
        $hit = @($Clients | Where-Object { (Split-Path -Leaf $_) -ieq $Client })
        if ($hit.Count -eq 0) {
            Stop-Install ("No client folder named '$Client' found. Found: " + (($Clients | ForEach-Object { Split-Path -Leaf $_ }) -join ', ')) 2
        }
        return $hit[0]
    }
    # Preselect WoW Forever when it is among them.
    $default = 0
    $isForever = $false
    foreach ($n in $script:ForeverNames) {
        for ($i = 0; $i -lt $Clients.Count; $i++) {
            if ((Split-Path -Leaf $Clients[$i]) -ieq $n) { $default = $i; $isForever = $true; break }
        }
        if ($isForever) { break }
    }
    if ($Clients.Count -eq 1) { return $Clients[0] }
    if ($Yes) {
        if ($isForever) { return $Clients[$default] }
        Stop-Install 'Several WoW clients found and none is WoW Forever. Use -Client <folder name> to choose.' 2
    }
    Say ''
    Say 'Several WoW clients found:'
    for ($i = 0; $i -lt $Clients.Count; $i++) {
        Say ('  [{0}] {1}  ({2})' -f ($i + 1), $Clients[$i], (Get-ClientLabel $Clients[$i]))
    }
    while ($true) {
        $answer = Read-Host ("Install into which one? Type a number, or press Enter for [{0}]" -f ($default + 1))
        if (-not $answer) { return $Clients[$default] }
        $n = 0
        if ([int]::TryParse($answer.Trim(), [ref]$n) -and $n -ge 1 -and $n -le $Clients.Count) { return $Clients[$n - 1] }
        Say 'Please type one of the numbers above.' 'Yellow'
    }
}

function Find-WowClients {
    # 1. A folder given on the command line or in CRAFTRANK_WOW_DIR.
    if ($WowDir) {
        $root = ConvertTo-FolderPath $WowDir
        if (-not $root) { Stop-Install "Folder not found: $WowDir" 2 }
        $clients = Get-WowClients $root
        if ($clients.Count -eq 0) { Stop-Install "No WoW client (Interface, WTF or Wow*.exe) found in: $root" 2 }
        return , $clients
    }
    # 2. Search the usual places.
    $all = New-Object System.Collections.ArrayList
    foreach ($r in (Get-WowRoots)) {
        foreach ($c in (Get-WowClients $r)) { [void]$all.Add($c) }
    }
    if ($all.Count -gt 0) { return , @($all.ToArray()) }
    # 3. Ask.
    if ($Yes) { Stop-Install 'World of Warcraft was not found. Use -WowDir <folder>.' 2 }
    Say 'World of Warcraft was not found in the usual places.' 'Yellow'
    for ($try = 0; $try -lt 3; $try++) {
        Say ''
        $answer = Read-Host 'Paste or drag the "World of Warcraft" folder here and press Enter (empty = cancel)'
        if (-not $answer) { Stop-Install 'Cancelled.' 2 }
        $root = ConvertTo-FolderPath $answer
        if (-not $root) { Say 'That folder does not exist.' 'Yellow'; continue }
        $clients = Get-WowClients $root
        if ($clients.Count -gt 0) { return , $clients }
        Say 'No WoW client (Interface, WTF or Wow*.exe) found in that folder.' 'Yellow'
    }
    Stop-Install 'World of Warcraft folder not found.' 2
}

function Install-Addon([string]$ClientPath, [string]$Src) {
    $addons = Join-Path (Join-Path $ClientPath 'Interface') 'AddOns'
    $target = Join-Path $addons 'CraftRank'
    $backup = Join-Path $addons 'CraftRank.bak'
    $staging = Join-Path $addons 'CraftRank.new'

    if (-not (Test-Path -LiteralPath $addons -PathType Container)) {
        Say "Creating $addons"
        [void](New-Item -ItemType Directory -Path $addons -Force)
    }
    $oldVersion = Get-TocVersion $target
    $hadOld = Test-Path -LiteralPath $target

    # Copy to a staging folder first, so a failed copy never damages the installed addon.
    if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
    Copy-Item -LiteralPath $Src -Destination $staging -Recurse -Force
    try {
        if ($hadOld) {
            if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Recurse -Force }
            Move-Item -LiteralPath $target -Destination $backup
        }
        Move-Item -LiteralPath $staging -Destination $target
    } catch {
        # Put the old version back.
        if ($hadOld -and (Test-Path -LiteralPath $backup) -and -not (Test-Path -LiteralPath $target)) {
            Move-Item -LiteralPath $backup -Destination $target
        }
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue }
        throw
    }
    return @{ Target = $target; Backup = $(if ($hadOld) { $backup } else { $null }); OldVersion = $oldVersion }
}

function Invoke-Main {
    Say 'CraftRank installer' 'Cyan'
    Say '-------------------'

    if (-not (Test-Path -LiteralPath (Join-Path $Source 'CraftRank.toc') -PathType Leaf)) {
        Stop-Install ("Cannot find the CraftRank addon folder next to this script ($Source).`nExtract the whole zip first (right-click, Extract All), then run the installer again.") 1
    }

    $clients = Find-WowClients
    $chosen = Select-WowClient ([string[]]$clients)
    Say ''
    Say "Client: $chosen  ($(Get-ClientLabel $chosen))"

    $running = Test-WowRunning
    if ($running) {
        Say 'World of Warcraft is running. The files can be replaced now, but you need /reload in game (or a restart) to load them.' 'Yellow'
    }

    $result = Install-Addon $chosen $Source
    $version = Get-TocVersion $result.Target
    if (-not $version) { Stop-Install "The copy finished but $($result.Target)\CraftRank.toc is missing." 1 }

    Say ''
    Say 'Done.' 'Green'
    Say "  Installed CraftRank $version"
    Say "  Location: $($result.Target)"
    if ($result.Backup) {
        $was = if ($result.OldVersion) { " (version $($result.OldVersion))" } else { '' }
        Say "  The previous CraftRank$was was kept as: $($result.Backup)"
        Say '  (Delete that folder when you no longer need it. Your settings and saved data were not touched.)'
    }
    Say ''
    Say 'Restart WoW, or type /reload in game if it is already running and you updated CraftRank.' 'Cyan'
    $script:ExitCode = 0
}

if ($MyInvocation.InvocationName -ne '.') {
    try {
        Invoke-Main
    } catch [System.UnauthorizedAccessException] {
        Say ''
        Say "Permission denied: $($_.Exception.Message)" 'Red'
        Say 'Windows did not let the installer write there. Close WoW and the Battle.net app, then right-click' 'Red'
        Say '"Install CraftRank (Windows).bat" and choose "Run as administrator".' 'Red'
        $script:ExitCode = 1
    } catch {
        Say ''
        Say "Error: $($_.Exception.Message)" 'Red'
        if ($_.Exception.Message -match 'denied|not permitted|access to the path') {
            Say 'If this is a permission problem, right-click the installer and choose "Run as administrator".' 'Red'
        }
    }
    Wait-Close
    exit $script:ExitCode
}
