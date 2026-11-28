package app.lifeos.mobile;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.os.Build;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.regex.Pattern;

final class AndroidUpdateInstaller {
    static final long MAX_APK_BYTES = 100L * 1024 * 1024;
    private static final Pattern VERSION = Pattern.compile("\\d+\\.\\d+\\.\\d+");
    private static final Pattern SHA256 = Pattern.compile("[0-9a-f]{64}");
    private static final Set<String> DOWNLOAD_HOSTS = Set.of("release-assets.githubusercontent.com");

    private AndroidUpdateInstaller() {}

    static File download(Context context, SiteOrigin site, String cookie, String userAgent) throws IOException {
        Release release = fetchRelease(site, cookie, userAgent);
        if (release.versionCode <= installedVersionCode(context)) {
            throw new IOException("当前 Android App 已是最新版本。");
        }

        File directory = new File(context.getCacheDir(), "updates");
        if (!directory.isDirectory() && !directory.mkdirs()) {
            throw new IOException("无法创建更新暂存目录。");
        }
        File apk = File.createTempFile("LifeOS-Android-", ".apk", directory);
        boolean complete = false;
        try {
            downloadApk(release, userAgent, apk);
            verifyApk(context, release, apk);
            complete = true;
            return apk;
        } finally {
            if (!complete) apk.delete();
        }
    }

    static boolean isAllowedDownloadUrl(String value) {
        try {
            URI uri = new URI(value);
            return "https".equalsIgnoreCase(uri.getScheme())
                    && uri.getHost() != null
                    && DOWNLOAD_HOSTS.contains(uri.getHost().toLowerCase())
                    && uri.getRawUserInfo() == null
                    && (uri.getPort() == -1 || uri.getPort() == 443)
                    && uri.getRawPath() != null
                    && uri.getRawPath().startsWith("/");
        } catch (Exception error) {
            return false;
        }
    }

    private static Release fetchRelease(SiteOrigin site, String cookie, String userAgent) throws IOException {
        HttpURLConnection connection = open(site.androidReleaseUrl(true), cookie, userAgent);
        try {
            connection.setRequestProperty("Accept", "application/json");
            if (connection.getResponseCode() != HttpURLConnection.HTTP_OK) {
                throw new IOException("无法获取 Android 更新信息。");
            }
            if (connection.getContentLengthLong() > 64 * 1024) {
                throw new IOException("Android 更新信息过大。");
            }
            byte[] payload;
            try (InputStream input = connection.getInputStream()) {
                ByteArrayOutputStream output = new ByteArrayOutputStream();
                byte[] buffer = new byte[4096];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    output.write(buffer, 0, count);
                    if (output.size() > 64 * 1024) break;
                }
                payload = output.toByteArray();
            }
            if (payload.length > 64 * 1024) throw new IOException("Android 更新信息过大。");
            try {
                JSONObject json = new JSONObject(new String(payload, java.nio.charset.StandardCharsets.UTF_8));
                String version = json.getString("version");
                int versionCode = json.getInt("versionCode");
                long size = json.getLong("size");
                String digest = json.getString("sha256");
                String downloadUrl = json.getString("downloadUrl");
                if (!VERSION.matcher(version).matches() || versionCode < 1
                        || size < 1 || size > MAX_APK_BYTES
                        || !SHA256.matcher(digest).matches()
                        || !isAllowedDownloadUrl(downloadUrl)) {
                    throw new IOException("Android 更新信息无效。");
                }
                return new Release(version, versionCode, size, digest, downloadUrl);
            } catch (JSONException error) {
                throw new IOException("Android 更新信息格式无效。", error);
            }
        } finally {
            connection.disconnect();
        }
    }

    private static void downloadApk(Release release, String userAgent, File destination) throws IOException {
        HttpURLConnection connection = open(release.downloadUrl, null, userAgent);
        try {
            connection.setRequestProperty("Accept", "application/vnd.android.package-archive");
            if (connection.getResponseCode() != HttpURLConnection.HTTP_OK) {
                throw new IOException("Android 安装包下载失败。");
            }
            long contentLength = connection.getContentLengthLong();
            if (contentLength > MAX_APK_BYTES || (contentLength >= 0 && contentLength != release.size)) {
                throw new IOException("Android 安装包大小与发布信息不符。");
            }

            MessageDigest digest = sha256();
            long total = 0;
            try (InputStream input = connection.getInputStream();
                 FileOutputStream output = new FileOutputStream(destination)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    total += count;
                    if (total > release.size || total > MAX_APK_BYTES) {
                        throw new IOException("Android 安装包超过允许大小。");
                    }
                    digest.update(buffer, 0, count);
                    output.write(buffer, 0, count);
                }
            }
            if (total != release.size || !toHex(digest.digest()).equals(release.sha256)) {
                throw new IOException("Android 安装包校验失败，请重试。");
            }
        } finally {
            connection.disconnect();
        }
    }

    private static void verifyApk(Context context, Release release, File apk) throws IOException {
        PackageManager manager = context.getPackageManager();
        PackageInfo candidate;
        PackageInfo installed;
        try {
            if (Build.VERSION.SDK_INT >= 33) {
                candidate = manager.getPackageArchiveInfo(apk.getAbsolutePath(),
                        PackageManager.PackageInfoFlags.of(PackageManager.GET_SIGNING_CERTIFICATES));
                installed = manager.getPackageInfo(context.getPackageName(),
                        PackageManager.PackageInfoFlags.of(PackageManager.GET_SIGNING_CERTIFICATES));
            } else {
                candidate = manager.getPackageArchiveInfo(apk.getAbsolutePath(),
                        PackageManager.GET_SIGNING_CERTIFICATES);
                installed = manager.getPackageInfo(context.getPackageName(),
                        PackageManager.GET_SIGNING_CERTIFICATES);
            }
        } catch (PackageManager.NameNotFoundException error) {
            throw new IOException("无法读取已安装的 LifeOS 版本。", error);
        }
        if (candidate == null || !context.getPackageName().equals(candidate.packageName)
                || !release.version.equals(candidate.versionName)
                || packageVersionCode(candidate) != release.versionCode
                || release.versionCode <= packageVersionCode(installed)
                || !sameSigners(installed, candidate)) {
            throw new IOException("安装包与此 LifeOS 不匹配，或签名与版本校验失败。");
        }
    }

    private static boolean sameSigners(PackageInfo installed, PackageInfo candidate) {
        Signature[] installedSignatures = signatures(installed);
        Signature[] candidateSignatures = signatures(candidate);
        if (installedSignatures == null || candidateSignatures == null) return false;
        Set<String> installedSet = new HashSet<>();
        Set<String> candidateSet = new HashSet<>();
        Arrays.stream(installedSignatures).forEach(signature -> installedSet.add(signature.toCharsString()));
        Arrays.stream(candidateSignatures).forEach(signature -> candidateSet.add(signature.toCharsString()));
        return installedSet.equals(candidateSet);
    }

    private static Signature[] signatures(PackageInfo info) {
        if (Build.VERSION.SDK_INT >= 28 && info.signingInfo != null) {
            return info.signingInfo.getApkContentsSigners();
        }
        return info.signatures;
    }

    private static long installedVersionCode(Context context) throws IOException {
        try {
            if (Build.VERSION.SDK_INT >= 28) {
                return context.getPackageManager().getPackageInfo(
                        context.getPackageName(), PackageManager.PackageInfoFlags.of(0)).getLongVersionCode();
            }
            return context.getPackageManager().getPackageInfo(context.getPackageName(), 0).versionCode;
        } catch (PackageManager.NameNotFoundException error) {
            throw new IOException("无法读取已安装的 LifeOS 版本。", error);
        }
    }

    private static long packageVersionCode(PackageInfo info) {
        return Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode;
    }

    private static HttpURLConnection open(String address, String cookie, String userAgent) throws IOException {
        Uri parsed = Uri.parse(address);
        if (!"https".equalsIgnoreCase(parsed.getScheme()) || parsed.getHost() == null) {
            throw new IOException("更新地址必须使用 HTTPS。");
        }
        URL url = new URL(address);
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setConnectTimeout(15_000);
        connection.setReadTimeout(30_000);
        connection.setRequestMethod("GET");
        connection.setRequestProperty("User-Agent", userAgent);
        if (cookie != null && !cookie.isEmpty()) connection.setRequestProperty("Cookie", cookie);
        return connection;
    }

    private static MessageDigest sha256() throws IOException {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException error) {
            throw new IOException("设备不支持安装包校验。", error);
        }
    }

    private static String toHex(byte[] bytes) {
        StringBuilder value = new StringBuilder(bytes.length * 2);
        for (byte item : bytes) value.append(String.format("%02x", item & 0xff));
        return value.toString();
    }

    private static final class Release {
        final String version;
        final long versionCode;
        final long size;
        final String sha256;
        final String downloadUrl;

        Release(String version, long versionCode, long size, String sha256, String downloadUrl) {
            this.version = version;
            this.versionCode = versionCode;
            this.size = size;
            this.sha256 = sha256;
            this.downloadUrl = downloadUrl;
        }
    }
}
