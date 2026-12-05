#requires -Version 5.1
<#
Owner-run evaluator-boundary setup. Dry-run by default.

It does NOT create accounts. A separate low-privilege evaluator identity and a reviewer
identity must already exist. Execution requires -Execute -OwnerApproved and an elevated
owner shell; it changes ACLs only. No credentials/tokens are handled or logged.

This script was not executed for the mission.
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$EvaluatorIdentity = 'OAEP-Evaluator',
    [string]$ReviewerIdentity = 'OAEP-Reviewer',
    [string]$KeyDirectory = (Join-Path $env:TEMP 'opencode\oaep-evaluator\keys'),
    [string]$SubmissionDirectory = (Join-Path $env:TEMP 'opencode\oaep-evaluator\submissions'),
    [switch]$Execute,
    [switch]$OwnerApproved
)

$ErrorActionPreference = 'Stop'

function Write-Plan { param([string]$Text) Write-Host "[DRY-RUN] $Text" -ForegroundColor Cyan }

if ($env:OPENCODE_SESSION_ID) { throw "Refused: run from an owner terminal, not an OpenCode agent session." }
if ([string]::IsNullOrWhiteSpace($EvaluatorIdentity) -or [string]::IsNullOrWhiteSpace($ReviewerIdentity)) {
    throw "Refused: evaluator and reviewer identities are required."
}
if ($EvaluatorIdentity -eq $ReviewerIdentity) { throw "Refused: evaluator and reviewer must differ." }
$keyRoot = [IO.Path]::GetFullPath($KeyDirectory)
$subRoot = [IO.Path]::GetFullPath($SubmissionDirectory)
if (-not $keyRoot.StartsWith([IO.Path]::GetFullPath($env:TEMP), [StringComparison]::OrdinalIgnoreCase)) {
    throw "Refused: key directory must be under the owner temp root."
}
if (-not $subRoot.StartsWith([IO.Path]::GetFullPath($env:TEMP), [StringComparison]::OrdinalIgnoreCase)) {
    throw "Refused: submission directory must be under the owner temp root."
}

if (-not $Execute) {
    Write-Plan "Would verify local identities: $EvaluatorIdentity, $ReviewerIdentity"
    Write-Plan "Would require existing key directory: $keyRoot"
    Write-Plan "Would create submission directory if absent: $subRoot"
    Write-Plan "Would remove inheritance and grant key read only to $EvaluatorIdentity + SYSTEM/Administrators; deny/grant no key access to $ReviewerIdentity."
    Write-Plan "Would grant submission write to $ReviewerIdentity and read/score access to $EvaluatorIdentity."
    Write-Plan "Would save the current key ACL for rollback (no key contents read)."
    Write-Plan "No account creation, ACL change, or file content read was performed."
    return
}

if (-not $OwnerApproved) { throw "Refused: -Execute requires -OwnerApproved." }
$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Refused: ACL setup requires an elevated owner shell."
}
foreach ($identity in @($EvaluatorIdentity, $ReviewerIdentity)) {
    if (-not (Get-LocalUser -Name $identity -ErrorAction SilentlyContinue)) {
        throw "Refused: local identity '$identity' does not exist; create it separately, do not auto-create."
    }
}
if (-not (Test-Path $keyRoot)) { throw "Refused: key directory does not exist. Place the key there via an owner-only path." }
New-Item -ItemType Directory -Force -Path $subRoot | Out-Null

$backup = Join-Path (Split-Path $keyRoot -Parent) 'key-acl-backup.txt'
& icacls $keyRoot /save $backup /T | Out-Null
if ($LASTEXITCODE -ne 0) { throw "ACL backup failed; no ACL change attempted." }

& icacls $keyRoot /inheritance:r /grant:r "${EvaluatorIdentity}:(OI)(CI)R" "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Key ACL setup failed." }
& icacls $keyRoot /remove "$ReviewerIdentity" | Out-Null
& icacls $subRoot /grant:r "${ReviewerIdentity}:(OI)(CI)W" "${EvaluatorIdentity}:(OI)(CI)R" "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Submission ACL setup failed." }

Write-Host "Evaluator boundary ACLs applied. Backup: $backup"
Write-Host "Run the evaluator as $EvaluatorIdentity; reviewer key access is expected to be denied."
