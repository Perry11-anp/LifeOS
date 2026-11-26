# LifeOS Android

Android 7.0 及以上可安装。用更新过的 Android System WebView 运行。应用通过配置的 LifeOS HTTPS 地址登录和读写云端数据。手机和电脑使用同一个 LifeOS 账户。

## GitHub 构建

在私有仓库的 **Settings → Secrets and variables → Actions → Variables** 设置 `LIFEOS_SITE_URL`。值为 LifeOS 的生产 HTTPS 域名，例如 `https://lifeos.example.com`，只填写网站来源。前端和后端的更新随网站部署生效，Android 本身变动时才需要重新构建 APK。

在 **Actions → Android APK** 运行工作流，下载运行结果的 APK 工件。将 APK 传到手机并安装。未配置签名时会生成 `LifeOS-Android-preview` 测试包。签名后会生成 `LifeOS-Android`，后续 APK 需要用同一密钥签名以覆盖更新。

在可信的本机上生成 Android 签名密钥，将密钥保存在仓库外并另存安全备份。在 **Actions → Secrets** 配置以下四项。

| 密钥 | 值 |
| --- | --- |
| `LIFEOS_ANDROID_KEYSTORE` | 密钥库文件的 Base64 编码 |
| `LIFEOS_ANDROID_KEYSTORE_PASSWORD` | 密钥库密码 |
| `LIFEOS_ANDROID_KEY_ALIAS` | 签名密钥别名 |
| `LIFEOS_ANDROID_KEY_PASSWORD` | 签名密钥密码 |

## 本机构建

需要 JDK 17、Gradle 8.11.1、Android SDK Platform 35。配置 `ANDROID_HOME` 后，在仓库根目录运行以下命令。把示例域名换成实际部署地址。

```powershell
$env:LIFEOS_SITE_URL = 'https://lifeos.example.com'
gradle -p mobile/android :app:testDebugUnitTest :app:assembleDebug
```

输出在 `app/build/outputs/apk/debug/app-debug.apk`。安装后验证登录、手机新增事项后电脑刷新可见、系统返回键、备份保存和选择备份恢复。程序更新只覆盖客户端，账户和记录由云端服务管理。
