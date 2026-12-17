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

---

## 中文说明

本目录用于存放SharePoint Online / OneDrive for Business版本历史管理相关脚本。

### 脚本一览

1. **`Remove-FileVersionsByDateRange.ps1`**（推荐）
   使用**PnP.PowerShell**按**精确UTC时间区间**批量删除文档库中的历史版本，同时完整保留文件当前版本以及目标时间窗之外的历史版本。
   - **典型场景**：多次失败的OneDrive自助还原或异常同步在特定时间段内产生大量历史版本导致空间配额爆满，但又必须保留更早时间点（如勒索加密前）的干净历史版本。
   - **为何不使用原生`New-SPOSiteFileVersionBatchDeleteJob`**：SPO自带的批量版本修剪机制是“删除最旧版本”或“仅保留最新N个版本”，会直接误删用于恢复的早期干净版本。
   - **前置条件**：执行账号需为目标站点的**站点集管理员(Site Collection Administrator)**；PnP.PowerShell(v2.12+)需在目标租户Entra ID中注册应用并授予SharePoint委派权限`AllSites.FullControl`，传入对应`-ClientId`。21V(世纪互联/Gallatin)租户请额外指定`-AzureEnvironment China`。
   - **安全机制**：脚本默认处于**预览模式(Dry Run)**，不执行删除并导出`DeletedVersions_Log.csv`供核对；建议先通过`-FolderServerRelativeUrl`在单个测试目录验证，核对无误后再加`-Execute`正式执行。注意：`Remove-PnPFileVersion`为**永久删除（不进回收站）**，大规模站点(5万+文件)操作前强烈建议先有PITR/备份兜底。

2. **`Set-LibraryVersioningSettings.ps1`**
   使用PnP.PowerShell批量配置SharePoint Online各站点集下非系统文档库的主/次版本数量上限（原文件名`VersionHistory.ps1`）。

3. **`legacy/`归档目录**
   存放2017年基于旧版CSOM列出版本历史的脚本（原`VersioningSettings.ps1`，现更名为`Get-VersionHistory-LegacyCSOM.ps1`）及其依赖DLL和模块，仅作历史参考。
