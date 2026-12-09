# Cloud mailbox check (CLAUDE.md "Cloud handoff"): announce a new entry in docs/handoff/for_cc.md on
# origin/handoff once. Runs as a Claude Code SessionStart and UserPromptSubmit hook (.claude/settings.json):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/handoff_check.ps1 -Event <event>
# Fetches origin/handoff quietly; if the blob SHA of for_cc.md differs from the one stored in
# <git common dir>/handoff_seen_for_cc, prints the announcement (as hook JSON: a one-line notice for Farid
# and the same text as context for Claude) and stores the new SHA. Prints nothing otherwise.
# Never fails the prompt: every error is swallowed and the exit code is always 0. Reads only git objects;
# no secrets, nothing from data/.
param([string]$Event = "")

$ErrorActionPreference = "SilentlyContinue"
try {
    $root = Split-Path -Parent $PSScriptRoot
    Push-Location $root
    git fetch --quiet origin handoff 2>$null | Out-Null
    $sha = (git rev-parse --verify --quiet "origin/handoff:docs/handoff/for_cc.md" 2>$null)
    if (-not $sha) { exit 0 }
    $sha = $sha.Trim()
    $common = (git rev-parse --git-common-dir 2>$null).Trim()
    if (-not [System.IO.Path]::IsPathRooted($common)) { $common = Join-Path $root $common }
    $seenFile = Join-Path $common "handoff_seen_for_cc"
    $seen = ""
    if (Test-Path $seenFile) { $seen = (Get-Content -Raw $seenFile).Trim() }
    if ($seen -eq $sha) { exit 0 }

    $text = (git show "origin/handoff:docs/handoff/for_cc.md" 2>$null) -join "`n"
    # First entry header: the first '## ' line after the '---' separator (the template's example header is
    # indented, so it never matches '^## ').
    $header = ""
    $afterSep = $false
    foreach ($line in ($text -split "`n")) {
        if ($line -match '^---\s*$') { $afterSep = $true; continue }
        if ($afterSep -and $line -match '^## ') { $header = $line.Substring(3).Trim(); break }
    }
    if (-not $header) { $header = "(no entry yet)" }
    $msg = "NEW CLOUD MAILBOX ENTRY: $header - read it with git show origin/handoff:docs/handoff/for_cc.md"
    Set-Content -Path $seenFile -Value $sha -Encoding ascii -NoNewline

    if ($Event) {
        $out = @{ systemMessage = $msg;
                  hookSpecificOutput = @{ hookEventName = $Event; additionalContext = $msg } }
        Write-Output ($out | ConvertTo-Json -Compress -Depth 4)
    } else {
        Write-Output $msg
    }
} catch {
} finally {
    Pop-Location 2>$null
}
exit 0
