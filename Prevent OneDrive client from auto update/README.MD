# Currently we don't have a reliable method to prevent OneDrive from auto-upgrading, do we?

The answer is - No we don't, this scenario is not supported. Currenty there's no official settings or configurations that can help on this, Microsoft does not recommend to disable automatic updates, Mcirosoft believes in the importance of these updates for maintaining the security, performance, and overall functionality of products.

Here in this article I will share some thoughs, but pls note, not all of them are supported by Microsoft, and some of them may not reliable as the product itself as well as the design may change, so pls check them out with caution.

#### Using GPO can only control OneDrive to stay on a specific ring, but it will still auto-update after that ring is updated: https://learn.microsoft.com/en-us/sharepoint/use-group-policy#set-the-sync-app-update-ring

#### The Task Scheduler method mentioned in https://www.coretechnologies.com/blog/miscellaneous/disable-onedrive-automatic-updates (stop auto update tasks in task scheudler) also doesn't prevent OneDrive.exe from checking and automatically updating to a new version.

#### Disabling the endpoint, "oneclient.sfx.ms" seems to be the only effective way to stop OneDrive from auto-updating, but this is not supported by Microsoft (this can also be done by network layer):
```
1. Run Notepad as an administrator.
2. Navigate to and open the hosts file (located at c:\Windows\System32\drivers\etc\hosts).
3. Add the following line to the end of the file:
   
   127.0.0.1                  oneclient.sfx.ms
   
4. Save the file.
5. Keep in mind that by making this change, OneDrive (onedrive.exe with user context and svchost.exe with SYSTEM) will no longer update automatically until "oneclient.sfx.ms" is unblocked. You can manually update it by downloading and installing the updates, but it won't update automatically.
```

#### Locking the update.xml file, which controls OneDrive updates, including standalone and embedded updates,  Microsoft doesn't support this either:
![Alt text](image.png)
![Alt text](image-1.png)

---

## 中文说明

### 目前是否存在可靠的方法阻止OneDrive客户端自动升级？

答案是：**没有**，该场景目前**不受官方支持**。当前不存在官方设置或配置可以禁用OneDrive自动更新，微软也不建议关闭自动更新，因为更新对于保障产品的安全性、性能与整体功能至关重要。

以下分享几种常见思路与实测结论。**请注意：其中部分方法不受微软官方支持，且随着产品迭代与架构调整可能失效，请谨慎评估后使用。**

#### 1. 通过组策略(GPO)控制更新通道
使用GPO只能将OneDrive固定在特定的更新环(Ring)，当该Ring发布新版本时，客户端仍会自动更新：
https://learn.microsoft.com/en-us/sharepoint/use-group-policy#set-the-sync-app-update-ring

#### 2. 禁用计划任务(Task Scheduler)
参考文章 https://www.coretechnologies.com/blog/miscellaneous/disable-onedrive-automatic-updates 中提到的“在任务计划程序中停用自动更新任务”，实际**无法阻止**`OneDrive.exe`自行检查并自动升级到新版本。

#### 3. 屏蔽更新域名`oneclient.sfx.ms`（不受微软官方支持）
目前来看，拦截`oneclient.sfx.ms`端点似乎是唯一能有效阻止OneDrive自动更新的方式（也可以在网络/防火墙层统一拦截）：

1. 以管理员身份运行记事本(Notepad)。
2. 打开本机hosts文件（路径：`C:\Windows\System32\drivers\etc\hosts`）。
3. 在文件末尾添加以下记录：
   ```text
   127.0.0.1                  oneclient.sfx.ms
   ```
4. 保存文件。
5. 注意：生效后，OneDrive（包括用户上下文运行的`OneDrive.exe`及SYSTEM上下文运行的`svchost.exe`）将不再自动更新，直至解除对`oneclient.sfx.ms`的拦截；期间如需升级，仍可手动下载安装包进行更新。

#### 4. 锁定`update.xml`文件（不受微软官方支持）
通过权限控制锁定负责管理OneDrive更新（含独立安装与内置更新）的`update.xml`文件（具体位置与权限设置参考上方两张截图）。该方法同样不受微软官方支持。
