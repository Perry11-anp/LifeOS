# LifeOS Android

Android 7.0 及以上可安装。用更新过的 Android System WebView 运行。应用通过配置的 LifeOS HTTPS 地址登录和读写云端数据。手机和电脑使用同一个 LifeOS 账户。

## GitHub 构建

在私有仓库的 **Settings → Secrets and variables → Actions → Variables** 设置 `LIFEOS_SITE_URL`。值为 LifeOS 的生产 HTTPS 域名，例如 `https://lifeos.example.com`，只填写网站来源。前端和后端的更新随网站部署生效，Android 本身变动时才需要重新构建 APK。

在 **Actions → Android APK** 运行工作流。未配置签名时只生成 `LifeOS-Android-preview` 测试工件。配置签名后，工作流保留 `LifeOS-Android` 工件并在私有仓库创建正式 GitHub Release，发布名为 `LifeOS-Android.apk` 的安装包。`versionCode` 按 GitHub Actions 运行编号递增；后续 APK 必须使用同一签名密钥。

在可信的本机上生成 Android 签名密钥，将密钥保存在仓库外并另存安全备份。在 **Actions → Secrets** 配置以下四项。

| 密钥 | 值 |
| --- | --- |
| `LIFEOS_ANDROID_KEYSTORE` | 密钥库文件的 Base64 编码 |
| `LIFEOS_ANDROID_KEYSTORE_PASSWORD` | 密钥库密码 |
| `LIFEOS_ANDROID_KEY_ALIAS` | 签名密钥别名 |
| `LIFEOS_ANDROID_KEY_PASSWORD` | 签名密钥密码 |

## App 内检查和安装 APK

云端设置页部署后，登录的 Android App 可在「数据与设置 → 应用更新」检查原生 APK。为让 Vercel 能读取私有 Release，在 Vercel 项目 **Production Environment Variables** 配置：

| 变量 | 值 |
| --- | --- |
| `LIFEOS_ANDROID_GITHUB_REPOSITORY` | 私有 GitHub 仓库的 `owner/repository` |
| `LIFEOS_ANDROID_RELEASE_TOKEN` | 仅对该仓库有 `Contents: Read-only` 权限的 GitHub fine-grained token |

保存变量后重新部署 Vercel。点击「下载并安装 APK」后，App 会验证下载大小、SHA-256、应用包名、版本号和签名，再打开 Android 系统安装确认。Android 8 及以上首次使用时，需在系统设置允许 LifeOS「安装未知应用」；安装本身仍需用户在系统对话框确认。预览 APK 不会发布到更新渠道。

## 本机构建

需要 JDK 17、Gradle 8.11.1、Android SDK Platform 35。配置 `ANDROID_HOME` 后，在仓库根目录运行以下命令。把示例域名换成实际部署地址。

```powershell
$env:LIFEOS_SITE_URL = 'https://lifeos.example.com'
gradle -p mobile/android :app:testDebugUnitTest :app:assembleDebug
```

输出在 `app/build/outputs/apk/debug/app-debug.apk`。安装后验证登录、手机新增事项后电脑刷新可见、系统返回键、备份保存和选择备份恢复。程序更新只覆盖客户端，账户和记录由云端服务管理。
