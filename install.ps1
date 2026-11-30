# Install the exposure-window skill into the AI coding tools on this machine (Windows PowerShell).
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
param(
    [switch]$Apply,
    [string[]]$Only = @()
)
$ErrorActionPreference = "Stop"

$Name = "exposure-window"
$Repo = "CodeTonight-SA/exposure-window"
$RepoUrl = "https://github.com/$Repo"
$Here = $PSScriptRoot

if (-not (Test-Path (Join-Path $Here "exposure_window\__init__.py")) -or
    -not (Test-Path (Join-Path $Here "skills\$Name\SKILL.md"))) {
    Write-Error "install.ps1: run this from a clone of $RepoUrl"
    exit 2
}

function Wanted([string]$Target) { return ($Only.Count -eq 0) -or ($Only -contains $Target) }
function Has([string]$Command) { return [bool](Get-Command $Command -ErrorAction SilentlyContinue) }

function Invoke-Step([string[]]$Command) {
    if ($Apply) {
        Write-Output "  running: $($Command -join ' ')"
        & $Command[0] $Command[1..($Command.Count - 1)]
    } else {
        Write-Output "  would run: $($Command -join ' ')"
    }
}

function Get-TreeHash([string]$Folder) {
    # One hash over every file's relative path and contents, ignoring __pycache__.
    $files = Get-ChildItem -Path $Folder -Recurse -File | Where-Object { $_.FullName -notmatch '__pycache__' } |
        Sort-Object FullName
    $lines = foreach ($file in $files) {
        $relative = $file.FullName.Substring($Folder.Length)
        "$relative $((Get-FileHash -Algorithm SHA256 $file.FullName).Hash)"
    }
    return ($lines -join "`n")
}

function Copy-Skill([string]$Parent) {
    $dest = Join-Path $Parent $Name
    $stage = Join-Path ([System.IO.Path]::GetTempPath()) ("$Name-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path (Join-Path $stage "vendor") -Force | Out-Null
    Copy-Item -Path (Join-Path $Here "skills\$Name\*") -Destination $stage -Recurse -Force
    Copy-Item -Path (Join-Path $Here "exposure_window") -Destination (Join-Path $stage "vendor") -Recurse -Force
    Get-ChildItem -Path $stage -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
    if ((Test-Path $dest) -and ((Get-TreeHash $stage) -eq (Get-TreeHash $dest))) {
        Write-Output "  $dest is already up to date"
    } elseif (-not $Apply) {
        Write-Output "  would copy the skill to $dest"
    } else {
        New-Item -ItemType Directory -Path $Parent -Force | Out-Null
        if (Test-Path $dest) {
            $backup = "$dest.bak-$(Get-Date -Format yyyyMMddHHmmss)"
            Move-Item -Path $dest -Destination $backup
            Write-Output "  kept the previous copy as $backup"
        }
        Copy-Item -Path $stage -Destination $dest -Recurse
        Write-Output "  copied the skill to $dest"
    }
    Remove-Item -Path $stage -Recurse -Force
}

if (-not $Apply) { Write-Output "Dry run: nothing will change. Run again with -Apply to install." }
$found = $false

if ((Wanted "claude") -and (Has "claude")) {
    Write-Output "Claude Code:"
    if ((claude plugin list 2>$null | Out-String) -match "$Name@$Name") {
        Write-Output "  the $Name plugin is already installed"
    } else {
        if (-not ((claude plugin marketplace list 2>$null | Out-String) -match $Name)) {
            Invoke-Step @("claude", "plugin", "marketplace", "add", $Repo)
        }
        Invoke-Step @("claude", "plugin", "install", "$Name@$Name")
    }
    $found = $true
}
if ((Wanted "codex") -and (Has "codex")) {
    Write-Output "Codex:"
    if (-not ((codex plugin marketplace list 2>$null | Out-String) -match $Name)) {
        Invoke-Step @("codex", "plugin", "marketplace", "add", $RepoUrl)
    }
    Invoke-Step @("codex", "plugin", "add", "$Name@$Name")
    $found = $true
}
if ((Wanted "gemini") -and (Has "gemini")) {
    Write-Output "Gemini CLI:"
    if ((gemini extensions list 2>$null | Out-String) -match $Name) {
        Write-Output "  the $Name extension is already installed"
    } else {
        Invoke-Step @("gemini", "extensions", "install", $RepoUrl, "--consent")
    }
    $found = $true
}
if ((Wanted "opencode") -and ((Has "opencode") -or (Test-Path (Join-Path $HOME ".config\opencode")))) {
    Write-Output "OpenCode:"
    Copy-Skill (Join-Path $HOME ".config\opencode\skills")
    $found = $true
}
if (Wanted "generic") {
    Write-Output "Any tool that reads ~/.agents/skills (Cursor and GitHub Copilot among them):"
    Copy-Skill (Join-Path $HOME ".agents\skills")
    $found = $true
}
if (-not $found) { Write-Output "No matching tool found. See docs\install\ for manual steps." }
