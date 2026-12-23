package app.lifeos.mobile;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Insets;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Arrays;
import java.util.Collections;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipFile;

public final class MainActivity extends Activity {
    private static final int OPEN_DOCUMENT = 1;
    private static final int SAVE_BACKUP = 2;
    private static final int ALLOW_INSTALL_SOURCE = 3;
    private static final int INSTALL_APK = 4;
    private static final Pattern BACKUP_NAME = Pattern.compile(
            "filename=\"(LifeOS(?:-[0-9]{4}-[0-9]{2}-[0-9]{2})?\\.lifeos)\"");
    private static final Pattern STAGED_NAME = Pattern.compile("lifeos-export-[0-9]+\\.lifeos");

    private final SiteOrigin site = new SiteOrigin(BuildConfig.SITE_URL);
    private final ExecutorService files = Executors.newSingleThreadExecutor();
    private WebView webView;
    private LinearLayout offline;
    private String retryUrl;
    private ValueCallback<Uri[]> openFile;
    private File stagedBackup;
    private File pendingUpdateApk;
    private String stagedTransfer;
    private boolean backupPending;
    private boolean androidUpdatePending;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout container = new FrameLayout(this);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            container.setOnApplyWindowInsetsListener((view, insets) -> {
                Insets padding = insets.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(padding.left, padding.top, padding.right, padding.bottom);
                return WindowInsets.CONSUMED;
            });
        }

        webView = new WebView(this);
        container.addView(webView, new FrameLayout.LayoutParams(-1, -1));
        offline = buildOfflineView();
        container.addView(offline, new FrameLayout.LayoutParams(-1, -1));
        setContentView(container);

        String stagedName = state == null ? null : state.getString("stagedBackup");
        if (stagedName != null && STAGED_NAME.matcher(stagedName).matches()) {
            stagedBackup = new File(getCacheDir(), stagedName);
            stagedTransfer = state.getString("stagedTransfer");
            backupPending = stagedBackup.isFile();
        }
        configureWebView();
        retryUrl = site.home();
        if (state == null || webView.restoreState(state) == null || !site.contains(webView.getUrl())) {
            webView.loadUrl(retryUrl);
        }
    }

    private LinearLayout buildOfflineView() {
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setVisibility(View.GONE);
        TextView heading = new TextView(this);
        heading.setText(R.string.load_error);
        heading.setTextSize(18);
        panel.addView(heading);
        Button retry = new Button(this);
        retry.setText(R.string.retry);
        retry.setOnClickListener(view -> webView.loadUrl(retryUrl));
        panel.addView(retry);
        return panel;
    }

    private void configureWebView() {
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        // The system file picker returns user-approved content URIs for uploads.
        settings.setAllowContentAccess(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setGeolocationEnabled(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setUserAgentString(settings.getUserAgentString() + " LifeOSAndroid/"
                + BuildConfig.VERSION_NAME + "+" + BuildConfig.VERSION_CODE);
        webView.addJavascriptInterface(new AndroidUpdateBridge(), "LifeOSAndroidUpdate");
        CookieManager.getInstance().setAcceptThirdPartyCookies(webView, false);
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !site.contains(request.getUrl().toString());
            }

            @Override
            @SuppressWarnings("deprecation")
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return !site.contains(url);
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                String scheme = request.getUrl().getScheme();
                if ("content".equalsIgnoreCase(scheme) || "file".equalsIgnoreCase(scheme)) {
                    return new WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden",
                            Collections.emptyMap(), null);
                }
                return null;
            }

            @Override
            public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
                if (!site.contains(url)) {
                    view.stopLoading();
                    showLoadError();
                    return;
                }
                if (!site.isBackup(url)) retryUrl = url;
                offline.setVisibility(View.GONE);
                webView.setVisibility(View.VISIBLE);
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) showLoadError();
            }

            @Override
            public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                if (request.isForMainFrame()) showLoadError();
            }

            @Override
            public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                handler.cancel();
                if (site.contains(error.getUrl())) showLoadError();
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(PermissionRequest request) {
                request.deny();
            }

            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (openFile != null) openFile.onReceiveValue(null);
                openFile = callback;
                Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE);
                String[] mimeTypes = Arrays.stream(params.getAcceptTypes())
                        .filter(type -> type.contains("/") && !type.contains(","))
                        .toArray(String[]::new);
                picker.setType(mimeTypes.length == 1 ? mimeTypes[0] : "*/*");
                if (mimeTypes.length > 1) picker.putExtra(Intent.EXTRA_MIME_TYPES, mimeTypes);
                try {
                    startActivityForResult(picker, OPEN_DOCUMENT);
                } catch (ActivityNotFoundException error) {
                    callback.onReceiveValue(null);
                    openFile = null;
                    message(R.string.file_picker_error);
                }
                return true;
            }
        });
        webView.setDownloadListener((url, userAgent, disposition, mimeType, contentLength) ->
                stageBackup(url, userAgent, disposition));
    }

    private void stageBackup(String url, String userAgent, String disposition) {
        String backupUrl = site.backupUrl(url);
        if (backupPending || backupUrl == null || !site.contains(webView.getUrl())) return;
        Matcher name = BACKUP_NAME.matcher(disposition == null ? "" : disposition);
        String displayName = name.find() ? name.group(1) : "LifeOS.lifeos";
        String cookie = CookieManager.getInstance().getCookie(backupUrl);
        backupPending = true;
        message(R.string.preparing_backup);
        files.execute(() -> {
            File received = null;
            try {
                received = File.createTempFile("lifeos-export-", ".lifeos", getCacheDir());
                String transfer;
                try (OutputStream output = new FileOutputStream(received)) {
                    transfer = new BackupDownloader(site, cookie, userAgent).download(backupUrl, output);
                }
                try (ZipFile archive = new ZipFile(received)) {
                    if (archive.getEntry("manifest.json") == null || archive.getEntry("lifeos.sqlite3") == null) {
                        throw new IOException("Invalid LifeOS backup");
                    }
                }
                File backup = received;
                runOnUiThread(() -> chooseBackupDestination(backup, displayName, transfer));
            } catch (IOException error) {
                if (received != null) received.delete();
                runOnUiThread(() -> {
                    backupPending = false;
                    message(R.string.backup_failure);
                });
            }
        });
    }

    private final class AndroidUpdateBridge {
        @JavascriptInterface
        public void install() {
            runOnUiThread(this::beginAndroidUpdate);
        }

        private void beginAndroidUpdate() {
            if (androidUpdatePending || !site.contains(webView.getUrl())) return;
            androidUpdatePending = true;
            reportAndroidUpdate("downloading");
            String cookie = CookieManager.getInstance().getCookie(site.home());
            String userAgent = webView.getSettings().getUserAgentString();
            files.execute(() -> {
                try {
                    File apk = AndroidUpdateInstaller.download(MainActivity.this, site, cookie, userAgent);
                    runOnUiThread(() -> {
                        if (isDestroyed() || isFinishing()) {
                            apk.delete();
                            androidUpdatePending = false;
                            return;
                        }
                        pendingUpdateApk = apk;
                        requestInstallPermissionOrLaunch();
                    });
                } catch (IOException error) {
                    runOnUiThread(() -> {
                        androidUpdatePending = false;
                        reportAndroidUpdate("error");
                        message(R.string.update_failure);
                    });
                }
            });
        }
    }

    private void requestInstallPermissionOrLaunch() {
        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
            reportAndroidUpdate("permission");
            Intent settings = new Intent(
                    Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName()));
            try {
                startActivityForResult(settings, ALLOW_INSTALL_SOURCE);
            } catch (ActivityNotFoundException error) {
                finishUpdate(false);
            }
            return;
        }
        launchInstaller();
    }

    private void launchInstaller() {
        if (pendingUpdateApk == null || !pendingUpdateApk.isFile()) {
            finishUpdate(false);
            return;
        }
        Uri packageUri = UpdateFileProvider.uri(this, pendingUpdateApk);
        Intent installer = new Intent(Intent.ACTION_INSTALL_PACKAGE)
                .setDataAndType(packageUri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        installer.putExtra(Intent.EXTRA_RETURN_RESULT, true);
        try {
            reportAndroidUpdate("ready");
            startActivityForResult(installer, INSTALL_APK);
        } catch (ActivityNotFoundException | SecurityException error) {
            finishUpdate(false);
        }
    }

    private void finishUpdate(boolean success) {
        if (pendingUpdateApk != null) pendingUpdateApk.delete();
        pendingUpdateApk = null;
        androidUpdatePending = false;
        reportAndroidUpdate(success ? "current" : "error");
        if (!success) message(R.string.update_failure);
    }

    private long installedVersionCode() {
        try {
            if (Build.VERSION.SDK_INT >= 28) {
                return getPackageManager().getPackageInfo(
                        getPackageName(), android.content.pm.PackageManager.PackageInfoFlags.of(0))
                        .getLongVersionCode();
            }
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionCode;
        } catch (android.content.pm.PackageManager.NameNotFoundException error) {
            return BuildConfig.VERSION_CODE;
        }
    }

    private void reportAndroidUpdate(String state) {
        if (webView == null || isDestroyed() || isFinishing()) return;
        runOnUiThread(() -> webView.evaluateJavascript(
                "window.dispatchEvent(new CustomEvent('lifeos:android-update-status',{detail:'" + state + "'}))",
                null));
    }

    private void chooseBackupDestination(File file, String displayName, String transfer) {
        if (isDestroyed() || isFinishing()) {
            file.delete();
            return;
        }
        stagedBackup = file;
        stagedTransfer = transfer;
        Intent destination = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType("application/octet-stream")
                .putExtra(Intent.EXTRA_TITLE, displayName);
        try {
            startActivityForResult(destination, SAVE_BACKUP);
        } catch (ActivityNotFoundException error) {
            stagedBackup = null;
            stagedTransfer = null;
            backupPending = false;
            file.delete();
            message(R.string.file_picker_error);
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        Uri uri = resultCode == RESULT_OK && data != null ? data.getData() : null;
        if (uri != null && !"content".equals(uri.getScheme())) uri = null;
        if (requestCode == OPEN_DOCUMENT && openFile != null) {
            openFile.onReceiveValue(uri == null ? null : new Uri[] { uri });
            openFile = null;
        } else if (requestCode == ALLOW_INSTALL_SOURCE) {
            if (Build.VERSION.SDK_INT >= 26 && getPackageManager().canRequestPackageInstalls()) {
                launchInstaller();
            } else {
                finishUpdate(false);
            }
        } else if (requestCode == INSTALL_APK) {
            finishUpdate(resultCode == RESULT_OK || installedVersionCode() > BuildConfig.VERSION_CODE);
        } else if (requestCode == SAVE_BACKUP && stagedBackup != null) {
            File file = stagedBackup;
            String transfer = stagedTransfer;
            stagedBackup = null;
            stagedTransfer = null;
            if (uri == null) {
                file.delete();
                backupPending = false;
                return;
            }
            Uri destination = uri;
            String cookie = CookieManager.getInstance().getCookie(site.home());
            String userAgent = webView.getSettings().getUserAgentString();
            files.execute(() -> {
                if (saveBackup(file, destination)) {
                    new BackupDownloader(site, cookie, userAgent).acknowledge(transfer);
                }
            });
        }
    }

    private boolean saveBackup(File file, Uri destination) {
        int status = R.string.backup_failure;
        try (InputStream input = new FileInputStream(file);
             OutputStream output = getContentResolver().openOutputStream(destination, "wt")) {
            if (output == null) throw new IOException("File provider unavailable");
            byte[] buffer = new byte[32768];
            int count;
            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
            status = R.string.backup_saved;
        } catch (IOException | SecurityException error) {
            status = R.string.backup_failure;
        } finally {
            file.delete();
        }
        int messageId = status;
        runOnUiThread(() -> {
            backupPending = false;
            message(messageId);
        });
        return status == R.string.backup_saved;
    }

    private void showLoadError() {
        webView.setVisibility(View.INVISIBLE);
        offline.setVisibility(View.VISIBLE);
    }

    private void message(int text) {
        if (!isDestroyed() && !isFinishing()) Toast.makeText(this, text, Toast.LENGTH_SHORT).show();
    }

    @Override
    public void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        webView.saveState(state);
        if (stagedBackup != null) {
            state.putString("stagedBackup", stagedBackup.getName());
            state.putString("stagedTransfer", stagedTransfer);
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        // The page first closes what is open above it: a sheet, a dialog, a menu.
        webView.evaluateJavascript("window.lifeosBack ? window.lifeosBack() : false", closed -> {
            if ("true".equals(closed) || isDestroyed()) return;
            if (webView.canGoBack()) webView.goBack();
            else super.onBackPressed();
        });
    }

    @Override
    protected void onDestroy() {
        if (openFile != null) openFile.onReceiveValue(null);
        if (isFinishing() && stagedBackup != null) stagedBackup.delete();
        files.shutdownNow();
        ((FrameLayout) webView.getParent()).removeView(webView);
        webView.destroy();
        super.onDestroy();
    }
}
