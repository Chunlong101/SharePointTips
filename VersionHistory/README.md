# VersionHistory

SharePoint Online / OneDrive for Business version history management scripts.

## Scripts

### 1. `Remove-FileVersionsByDateRange.ps1`

Deletes historical file versions created within a specific UTC time window using **PnP.PowerShell**, while keeping the current version and all versions outside the target time window intact.

#### Comparison with `New-SPOSiteFileVersionBatchDeleteJob`

| Feature | `New-SPOSiteFileVersionBatchDeleteJob` (SPO Native) | `Remove-FileVersionsByDateRange.ps1` (PnP.PowerShell) |
|:---|:---|:---|
| **Deletion Rule** | Delete versions *older* than X days, or keep only the *latest N* versions | Delete **only** historical versions created within `[StartUtc, EndUtc]` |
| **Preserves Older Versions?** | No (oldest versions are trimmed first) | Yes (versions before `StartUtc` and after `EndUtc` stay untouched) |
| **Scope** | Entire site collection | Target library, or a single folder via `-FolderServerRelativeUrl` |
| **Preview / Audit Log** | No per-version preview CSV | Built-in dry-run preview (default) + per-version CSV log |
| **Performance** | Server-side async job (fast on huge sites) | Client-side CSOM/REST loop (slower on 50k+ files; subject to throttling) |

#### Prerequisites

1. Your account is a **Site Collection Administrator** of the target SharePoint or OneDrive site.
2. `PnP.PowerShell` is installed (`Install-Module PnP.PowerShell -Scope CurrentUser`).
3. An Entra ID app is registered in the target tenant with SharePoint delegated permission `AllSites.FullControl`, and you have its **Application (Client) ID** (required by `PnP.PowerShell` v2.12+).

#### How to Use

1. **Preview first (default dry run, no deletion):**

```powershell
.\Remove-FileVersionsByDateRange.ps1 `
    -SiteUrl "https://contoso-my.sharepoint.com/personal/user_contoso_com" `
    -ClientId "<Entra-App-ClientId>" `
    -StartUtc "2026-12-10T16:00:00Z" `
    -EndUtc "2026-12-12T15:59:59Z"
```

> For **21V / Gallatin (China)** tenants, add `-AzureEnvironment China` and use your `*.sharepoint.cn` URL.

2. **Review `DeletedVersions_Log.csv`** generated in the current directory to confirm only the intended versions are matched.

3. **Test on a single folder (recommended) and execute deletion with `-Execute`:**

```powershell
.\Remove-FileVersionsByDateRange.ps1 `
    -SiteUrl "https://contoso-my.sharepoint.com/personal/user_contoso_com" `
    -ClientId "<Entra-App-ClientId>" `
    -FolderServerRelativeUrl "/personal/user_contoso_com/Documents/TestFolder" `
    -StartUtc "2026-12-10T16:00:00Z" `
    -EndUtc "2026-12-12T15:59:59Z" `
    -Execute
```

4. **Run across the entire library:** omit `-FolderServerRelativeUrl` and keep `-Execute`.

> **Warning:** `Remove-PnPFileVersion` **permanently deletes** historical versions (bypasses the Recycle Bin). Always inspect the preview CSV before passing `-Execute`.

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

本目录包含SharePoint Online / OneDrive for Business版本历史管理相关脚本。

### 1. `Remove-FileVersionsByDateRange.ps1`

基于**PnP.PowerShell**按**精确UTC时间区间**删除文档库中的历史版本，同时保留文件的当前版本及时间窗之外的所有历史版本。

#### 与原生`New-SPOSiteFileVersionBatchDeleteJob`的区别

| 对比维度 | `New-SPOSiteFileVersionBatchDeleteJob`(SPO原生) | `Remove-FileVersionsByDateRange.ps1`(本脚本) |
|:---|:---|:---|
| **删除规则** | 删除早于指定天数的旧版本，或仅保留最新N个版本 | **精准删除**`[StartUtc, EndUtc]`时间窗内产生的历史版本 |
| **是否保留更早版本** | 否（优先清理最旧版本） | 是（`StartUtc`之前与`EndUtc`之后的版本均不受影响） |
| **作用范围** | 整个站点集 | 指定文档库，或通过`-FolderServerRelativeUrl`限定单个目录 |
| **预览与审计日志** | 不支持逐版本预览CSV | 默认预览模式(Dry Run)，导出逐版本命中记录CSV |
| **执行性能** | 服务端异步作业（大站点速度快） | 客户端逐文件遍历（5万+文件耗时较长，需注意限流） |

#### 前置条件

1. 执行账号需为目标SharePoint/OneDrive站点的**站点集管理员(Site Collection Administrator)**。
2. 本地已安装`PnP.PowerShell`模块（`Install-Module PnP.PowerShell -Scope CurrentUser`）。
3. 已在目标租户Entra ID中注册应用，授予SharePoint委派权限`AllSites.FullControl`，并获取其**应用程序(客户端)ID(`ClientId`)**（`PnP.PowerShell` v2.12+必需）。

#### 使用步骤(How to Use)

1. **先跑预览模式（默认不删除任何数据）：**

```powershell
.\Remove-FileVersionsByDateRange.ps1 `
    -SiteUrl "https://contoso-my.sharepoint.com/personal/user_contoso_com" `
    -ClientId "<Entra应用ClientId>" `
    -StartUtc "2026-12-10T16:00:00Z" `
    -EndUtc "2026-12-12T15:59:59Z"
```

> 若目标为**21V(世纪互联/Gallatin)**租户，请使用`*.sharepoint.cn`地址并追加参数`-AzureEnvironment China`。

2. **核对当前目录生成的`DeletedVersions_Log.csv`**，确认命中的文件路径、版本号和创建时间完全符合预期。

3. **先在单个测试目录加`-Execute`执行正式删除（推荐）：**

```powershell
.\Remove-FileVersionsByDateRange.ps1 `
    -SiteUrl "https://contoso-my.sharepoint.com/personal/user_contoso_com" `
    -ClientId "<Entra应用ClientId>" `
    -FolderServerRelativeUrl "/personal/user_contoso_com/Documents/TestFolder" `
    -StartUtc "2026-12-10T16:00:00Z" `
    -EndUtc "2026-12-12T15:59:59Z" `
    -Execute
```

4. **全库正式清理**：确认测试目录效果无误后，去掉`-FolderServerRelativeUrl`参数并保留`-Execute`再次运行即可。

> **注意**：`Remove-PnPFileVersion`为**永久删除（不进回收站）**，正式执行前请务必先完成预览CSV核对。

### 2. `Set-LibraryVersioningSettings.ps1`

使用PnP.PowerShell批量配置SharePoint Online各站点集下非系统文档库的主/次版本数量上限（原文件名`VersionHistory.ps1`）。

### 3. `legacy/`归档目录

存放2017年基于旧版CSOM列出版本历史的脚本（原`VersioningSettings.ps1`，现更名为`Get-VersionHistory-LegacyCSOM.ps1`）及其依赖DLL和模块，仅作历史参考。
