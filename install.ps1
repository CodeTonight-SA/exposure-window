# Install the exposure-window skill into the AI coding tools on this machine (PowerShell).
#
# A dry run by default: it prints what it would do and changes nothing.
# Run it again with -Apply to do it. Running it twice changes nothing the
# second time.
#
#   .\install.ps1                          # show what would happen
#   .\install.ps1 -Apply                   # install for every tool found
#   .\install.ps1 -Apply -Only generic,opencode
#
# Targets: claude, codex, gemini, opencode, generic (~/.agents/skills, which
# Cursor and GitHub Copilot also read). Run it from a clone of the repository.
# -HomeDir installs under another folder instead of your home folder.
param(
    [switch]$Apply,
    [string[]]$Only = @(),
    [string]$HomeDir = $HOME
)
$ErrorActionPreference = "Stop"

$Name = "exposure-window"
$Repo = "CodeTonight-SA/exposure-window"
$RepoUrl = "https://github.com/$Repo"
$Known = @("claude", "codex", "gemini", "opencode", "generic")
$Here = $PSScriptRoot
# Backups live outside every skill folder: a copy left beside the skill would load as a second skill.
$BackupRoot = Join-Path $HomeDir ".exposure-window/backups"

function Stop-WithUsageError([string]$Message) {
    [Console]::Error.WriteLine("install.ps1: $Message")
    exit 2
}

function Test-Wanted([string]$Target) { return ($Targets.Count -eq 0) -or ($Targets -contains $Target) }
function Test-Command([string]$Command) { return [bool](Get-Command $Command -ErrorAction SilentlyContinue) }

# A tool's listing as one string; a tool that fails lists nothing.
function Get-Listing([string[]]$Command) {
    $rest = @($Command | Select-Object -Skip 1)
    try { return (& $Command[0] @rest 2>$null | Out-String) } catch { return "" }
}

function Invoke-Step([string[]]$Command) {
    if ($Apply) {
        Write-Output "  running: $($Command -join ' ')"
        $rest = @($Command | Select-Object -Skip 1)
        $global:LASTEXITCODE = 0
        & $Command[0] @rest
        # A failed native command does not stop PowerShell, so stop here, as install.sh does.
        if ($LASTEXITCODE -ne 0) {
            [Console]::Error.WriteLine("install.ps1: '$($Command -join ' ')' failed with exit code $LASTEXITCODE")
            exit $LASTEXITCODE
        }
    } else {
        Write-Output "  would run: $($Command -join ' ')"
    }
}

function Get-TreeHash([string]$Folder) {
    # One hash over every folder and file, by relative path and contents, ignoring __pycache__,
    # so it sees the same differences as install.sh's diff -r, empty folders and hidden files included.
    $root = (Get-Item -LiteralPath $Folder).FullName.TrimEnd('\', '/')
    $items = Get-ChildItem -LiteralPath $root -Recurse -Force |
        Where-Object { $_.FullName -notmatch '__pycache__' } | Sort-Object FullName
    $lines = foreach ($item in $items) {
        $relative = $item.FullName.Substring($root.Length).Replace('\', '/')
        if ($item.PSIsContainer) { "$relative/" }
        else { "$relative $((Get-FileHash -Algorithm SHA256 -LiteralPath $item.FullName).Hash)" }
    }
    return ($lines -join "`n")
}

function New-Stage {
    # The skill folder with its own copy of the package, so it works without the repository.
    $stage = Join-Path ([System.IO.Path]::GetTempPath()) ("$Name-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path (Join-Path $stage "vendor") -Force | Out-Null
    Get-ChildItem -LiteralPath (Join-Path $Here "skills/$Name") -Force | Copy-Item -Destination $stage -Recurse -Force
    Copy-Item -LiteralPath (Join-Path $Here "exposure_window") -Destination (Join-Path $stage "vendor") -Recurse -Force
    Get-ChildItem -LiteralPath $stage -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
    return $stage
}

function Copy-Skill([string]$Parent, [string]$Label) {
    $dest = Join-Path $Parent $Name
    $stage = New-Stage
    try {
        if ((Test-Path -LiteralPath $dest) -and ((Get-TreeHash $stage) -eq (Get-TreeHash $dest))) {
            Write-Output "  $dest is already up to date"
        } elseif (-not $Apply) {
            Write-Output "  would copy the skill to $dest"
        } else {
            # Copy next to the destination first, so the old copy is moved aside only once the new one is complete.
            New-Item -ItemType Directory -Path $Parent -Force | Out-Null
            $tmpDest = Join-Path $Parent ".$Name.new.$PID"
            Copy-Item -LiteralPath $stage -Destination $tmpDest -Recurse
            if (Test-Path -LiteralPath $dest) {
                $stamp = (Get-Date -Format yyyyMMddHHmmss) + "-" + [guid]::NewGuid().ToString("N").Substring(0, 6)
                $backup = Join-Path $BackupRoot "$Label-$stamp"
                New-Item -ItemType Directory -Path $backup -Force | Out-Null
                Move-Item -LiteralPath $dest -Destination (Join-Path $backup $Name)
                Write-Output "  kept the previous copy in $backup"
            }
            Move-Item -LiteralPath $tmpDest -Destination $dest
            Write-Output "  copied the skill to $dest"
        }
    } finally {
        Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$Targets = @($Only | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($PSBoundParameters.ContainsKey("Only") -and $Targets.Count -eq 0) {
    Stop-WithUsageError "-Only needs a comma-separated list of targets: $($Known -join ' ')"
}
foreach ($target in $Targets) {
    if ($Known -notcontains $target) { Stop-WithUsageError "unknown target: $target (choose from: $($Known -join ' '))" }
}
if (-not (Test-Path -LiteralPath (Join-Path $Here "exposure_window/__init__.py")) -or
    -not (Test-Path -LiteralPath (Join-Path $Here "skills/$Name/SKILL.md"))) {
    Stop-WithUsageError "run this from a clone of $RepoUrl"
}

if (-not $Apply) { Write-Output "Dry run: nothing will change. Run again with -Apply to install." }
$found = $false

if ((Test-Wanted "claude") -and (Test-Command "claude")) {
    Write-Output "Claude Code:"
    if ((Get-Listing @("claude", "plugin", "list")).Contains("$Name@$Name")) {
        Write-Output "  the $Name plugin is already installed"
    } else {
        if (-not (Get-Listing @("claude", "plugin", "marketplace", "list")).Contains($Name)) {
            Invoke-Step @("claude", "plugin", "marketplace", "add", $Repo)
        }
        Invoke-Step @("claude", "plugin", "install", "$Name@$Name")
    }
    $found = $true
}
if ((Test-Wanted "codex") -and (Test-Command "codex")) {
    Write-Output "Codex:"
    $row = ((Get-Listing @("codex", "plugin", "list")) -split "`n" | Where-Object { $_.Contains("$Name@$Name") }) -join " "
    if ($row.Contains("installed") -and -not $row.Contains("not installed")) {
        Write-Output "  the $Name plugin is already installed"
    } else {
        if (-not (Get-Listing @("codex", "plugin", "marketplace", "list")).Contains($Name)) {
            Invoke-Step @("codex", "plugin", "marketplace", "add", $RepoUrl)
        }
        Invoke-Step @("codex", "plugin", "add", "$Name@$Name")
    }
    $found = $true
}
if ((Test-Wanted "gemini") -and (Test-Command "gemini")) {
    Write-Output "Gemini CLI:"
    if ((Get-Listing @("gemini", "extensions", "list")).Contains($Name)) {
        Write-Output "  the $Name extension is already installed"
    } else {
        Invoke-Step @("gemini", "extensions", "install", $RepoUrl, "--consent")
    }
    $found = $true
}
if ((Test-Wanted "opencode") -and ((Test-Command "opencode") -or (Test-Path -LiteralPath (Join-Path $HomeDir ".config/opencode")))) {
    Write-Output "OpenCode:"
    Copy-Skill (Join-Path $HomeDir ".config/opencode/skills") "opencode"
    $found = $true
}
if (Test-Wanted "generic") {
    Write-Output "Any tool that reads ~/.agents/skills (Cursor and GitHub Copilot among them):"
    Copy-Skill (Join-Path $HomeDir ".agents/skills") "generic"
    $found = $true
}
if (-not $found) { Write-Output "No matching tool found. See docs/install/ for manual steps." }
