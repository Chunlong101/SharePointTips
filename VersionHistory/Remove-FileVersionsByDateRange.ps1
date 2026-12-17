<#
.SYNOPSIS
    Deletes SharePoint Online / OneDrive for Business historical file versions created within a specific UTC time window.

.DESCRIPTION
    Enumerates files in a target document library using PnP.PowerShell and deletes ONLY historical versions
    whose Created timestamp (UTC) falls between -StartUtc and -EndUtc (inclusive).
    The current (latest) file version and versions outside the specified window are preserved.

    By default, the script runs in PREVIEW mode (no deletions are performed) and exports all matched versions
    to a CSV log. Pass -Execute only after reviewing the preview CSV.

    WARNING: Remove-PnPFileVersion permanently deletes historical versions (bypasses the Recycle Bin).

.PARAMETER SiteUrl
    Target SharePoint site or OneDrive personal site URL.
    Example (Global): https://contoso-my.sharepoint.com/personal/user_contoso_com
    Example (21V/China): https://contoso-my.sharepoint.cn/personal/user_contoso_partner_onmschina_cn

.PARAMETER ClientId
    Entra ID (Azure AD) application Client ID registered in the target tenant with SharePoint delegated
    permission AllSites.FullControl (required by PnP.PowerShell 2.12+).

.PARAMETER StartUtc
    Inclusive start of the UTC time window (ISO 8601 format recommended, e.g. "2026-12-10T16:00:00Z").

.PARAMETER EndUtc
    Inclusive end of the UTC time window (ISO 8601 format recommended, e.g. "2026-12-12T15:59:59Z").

.PARAMETER ListTitle
    Document library title. Defaults to "Documents".

.PARAMETER FolderServerRelativeUrl
    Optional server-relative folder path prefix to scope the run to a specific folder (useful for testing).
    Example: /personal/user_contoso_com/Documents/TestFolder

.PARAMETER AzureEnvironment
    Target cloud environment for Connect-PnPOnline. Defaults to "Production". Use "China" for 21V/Gallatin.

.PARAMETER PageSize
    Batch page size for Get-PnPListItem. Defaults to 1000.

.PARAMETER LogPath
    Output CSV path for recording matched/deleted versions. Defaults to ".\DeletedVersions_Log.csv".

.PARAMETER Execute
    Actually delete matched historical versions. Omit this switch to run in safe preview-only mode.

.EXAMPLE
    # Preview mode (safe dry run) on 21V/Gallatin OneDrive
    .\Remove-FileVersionsByDateRange.ps1 `
        -SiteUrl "https://contoso-my.sharepoint.cn/personal/user_contoso_partner_onmschina_cn" `
        -ClientId "00000000-0000-0000-0000-000000000000" `
        -AzureEnvironment China `
        -StartUtc "2026-12-10T16:00:00Z" `
        -EndUtc "2026-12-12T15:59:59Z"

.EXAMPLE
    # Execute deletion on a single test folder first
    .\Remove-FileVersionsByDateRange.ps1 `
        -SiteUrl "https://contoso-my.sharepoint.com/personal/user_contoso_com" `
        -ClientId "00000000-0000-0000-0000-000000000000" `
        -FolderServerRelativeUrl "/personal/user_contoso_com/Documents/TestFolder" `
        -StartUtc "2026-12-10T16:00:00Z" `
        -EndUtc "2026-12-12T15:59:59Z" `
        -Execute
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$SiteUrl,

    [Parameter(Mandatory = $true)]
    [string]$ClientId,

    [Parameter(Mandatory = $true)]
    [DateTimeOffset]$StartUtc,

    [Parameter(Mandatory = $true)]
    [DateTimeOffset]$EndUtc,

    [string]$ListTitle = "Documents",

    [string]$FolderServerRelativeUrl = "",

    [ValidateSet("Production", "China", "Germany", "USGovernment", "USGovernmentHigh", "USGovernmentDoD")]
    [string]$AzureEnvironment = "Production",

    [ValidateRange(1, 5000)]
    [int]$PageSize = 1000,

    [string]$LogPath = ".\DeletedVersions_Log.csv",

    [switch]$Execute
)

$ErrorActionPreference = "Stop"

$start = $StartUtc.UtcDateTime
$end = $EndUtc.UtcDateTime
if ($start -gt $end) {
    throw "StartUtc ($($start.ToString('u'))) must be less than or equal to EndUtc ($($end.ToString('u')))."
}

$folderPrefix = ""
if (-not [string]::IsNullOrWhiteSpace($FolderServerRelativeUrl)) {
    $folderPrefix = $FolderServerRelativeUrl.TrimEnd("/") + "/"
}

$modeLabel = if ($Execute) { "EXECUTE (PERMANENT DELETE)" } else { "PREVIEW ONLY (DRY RUN)" }
Write-Host "Mode: $modeLabel" -ForegroundColor $(if ($Execute) { "Red" } else { "Cyan" })
Write-Host "Target: $SiteUrl | Library: $ListTitle | Window (UTC): $($start.ToString('yyyy-MM-dd HH:mm:ss')) -> $($end.ToString('yyyy-MM-dd HH:mm:ss'))" -ForegroundColor Cyan
if ($folderPrefix) {
    Write-Host "Folder filter: $folderPrefix" -ForegroundColor Cyan
}

Connect-PnPOnline -Url $SiteUrl -Interactive -ClientId $ClientId -AzureEnvironment $AzureEnvironment

$items = Get-PnPListItem -List $ListTitle -PageSize $PageSize -Fields "FileRef", "FSObjType"
$results = [System.Collections.Generic.List[PSObject]]::new()
[long]$totalBytes = 0
$processedFiles = 0

foreach ($item in $items) {
    if ($item["FSObjType"] -ne 0) { continue }

    $fileRef = [string]$item["FileRef"]
    if ($folderPrefix -and -not $fileRef.StartsWith($folderPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        continue
    }

    $processedFiles++
    try {
        $versions = Get-PnPFileVersion -Url $fileRef
        foreach ($v in $versions) {
            $createdUtc = $v.Created.ToUniversalTime()
            if ($createdUtc -ge $start -and $createdUtc -le $end) {
                $action = if ($Execute) { "Deleted" } else { "PreviewOnly" }
                if ($Execute) {
                    Remove-PnPFileVersion -Url $fileRef -Identity $v.Id -Force
                }
                $size = [long]$v.Size
                $totalBytes += $size
                $results.Add([PSCustomObject]@{
                    FileRef      = $fileRef
                    VersionId    = $v.Id
                    VersionLabel = $v.VersionLabel
                    CreatedUtc   = $createdUtc.ToString("yyyy-MM-dd HH:mm:ss")
                    SizeBytes    = $size
                    Action       = $action
                })
            }
        }
    }
    catch {
        Write-Warning "Failed on $fileRef : $($_.Exception.Message)"
    }
}

$results | Export-Csv -Path $LogPath -NoTypeInformation -Encoding UTF8
$totalMB = [Math]::Round($totalBytes / 1MB, 2)
Write-Host "Done. Scanned files: $processedFiles | Matched versions: $($results.Count) | Total size: $totalMB MB | Log: $LogPath" -ForegroundColor Green
