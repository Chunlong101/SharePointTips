# VersionHistory

SharePoint Online / OneDrive for Business version history management scripts.

## Scripts

### 1. `Remove-FileVersionsByDateRange.ps1`

Precisely deletes historical file versions created within a specific UTC time window using **PnP.PowerShell**, while keeping the current version and versions outside the target range intact.

**Typical scenario:** Repeated failed self-service OneDrive restores or bulk sync loops generate massive version bloat during a known date window and exhaust site storage quota, while older clean versions (for example, pre-ransomware versions) **must** be preserved.

> **Why not use `New-SPOSiteFileVersionBatchDeleteJob`?**
> Built-in SPO version trimming deletes the *oldest* versions or keeps only the *latest N* versions, which would permanently destroy older clean versions you still need for recovery.

#### Prerequisites

- Target account must be a **Site Collection Administrator** of the target SharePoint / OneDrive site.
- Install `PnP.PowerShell` (v2.12+ requires registering an Entra ID app in the target tenant with SharePoint delegated permission `AllSites.FullControl` and passing its `-ClientId`).

#### Usage

**Step 1 — Dry run (preview only, default behavior):**

```powershell
.\Remove-FileVersionsByDateRange.ps1 `
    -SiteUrl "https://contoso-my.sharepoint.com/personal/user_contoso_com" `
    -ClientId "<Entra-App-ClientId>" `
    -StartUtc "2026-12-10T16:00:00Z" `
    -EndUtc "2026-12-12T15:59:59Z"
```

For **21V / Gallatin (China)** tenants, add `-AzureEnvironment China`:

```powershell
.\Remove-FileVersionsByDateRange.ps1 `
    -SiteUrl "https://contoso-my.sharepoint.cn/personal/user_contoso_partner_onmschina_cn" `
    -ClientId "<21V-Entra-App-ClientId>" `
    -AzureEnvironment China `
    -StartUtc "2026-12-10T16:00:00Z" `
    -EndUtc "2026-12-12T15:59:59Z"
```

**Step 2 — Verify `DeletedVersions_Log.csv`, optionally test on one folder, then execute:**

```powershell
.\Remove-FileVersionsByDateRange.ps1 `
    -SiteUrl "https://contoso-my.sharepoint.com/personal/user_contoso_com" `
    -ClientId "<Entra-App-ClientId>" `
    -FolderServerRelativeUrl "/personal/user_contoso_com/Documents/TestFolder" `
    -StartUtc "2026-12-10T16:00:00Z" `
    -EndUtc "2026-12-12T15:59:59Z" `
    -Execute
```

#### Safety Notes

- `Remove-PnPFileVersion` **permanently deletes** historical versions (bypasses the Recycle Bin). Always inspect the preview CSV before passing `-Execute`.
- For very large libraries (50,000+ files), execution may take significant time and encounter SPO throttling; test on a single folder with `-FolderServerRelativeUrl` first and ensure a backup / PITR snapshot exists before irreversible cleanup.

---

### 2. `Set-LibraryVersioningSettings.ps1`

Bulk-configures major/minor version history limits across non-system document libraries in SharePoint Online site collections using PnP.PowerShell (previously named `VersionHistory.ps1`).

---

## `legacy/`

Archived 2017 CSOM-based version listing script and its bundled dependencies, retained for historical reference:

- `Get-VersionHistory-LegacyCSOM.ps1` (previously named `VersioningSettings.ps1`)
- `SPOMod20170306.psm1`
- `Microsoft.SharePoint.Client.dll`
- `Microsoft.SharePoint.Client.Runtime.dll`
