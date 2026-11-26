package app.lifeos.mobile;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Pattern;

final class BackupDownloader {
    private static final long MAX_BYTES = 513L * 1024 * 1024;
    private static final int MAX_PARTS = 512;
    private static final int MAX_MANIFEST_BYTES = 4096;
    private static final Pattern UUID = Pattern.compile(
            "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}");

    private final SiteOrigin site;
    private final String cookie;
    private final String userAgent;
    private final ConnectionFactory connections;

    BackupDownloader(SiteOrigin site, String cookie, String userAgent) {
        this(site, cookie, userAgent, address -> (HttpURLConnection) new URL(address).openConnection());
    }

    BackupDownloader(SiteOrigin site, String cookie, String userAgent, ConnectionFactory connections) {
        this.site = site;
        this.cookie = cookie;
        this.userAgent = userAgent;
        this.connections = connections;
    }

    String download(String url, OutputStream output) throws IOException {
        if (!site.isBackup(url)) throw new IOException("Unexpected backup URL");
        HttpURLConnection connection = open(url);
        try {
            String chunked = connection.getHeaderField("X-LifeOS-Download");
            if ("chunked".equalsIgnoreCase(chunked)) {
                JSONObject manifest;
                try (InputStream input = connection.getInputStream();
                     ByteArrayOutputStream manifestBytes = new ByteArrayOutputStream()) {
                    copy(input, manifestBytes, MAX_MANIFEST_BYTES);
                    manifest = new JSONObject(new String(manifestBytes.toByteArray(), StandardCharsets.UTF_8));
                } catch (JSONException error) {
                    throw new IOException("Bad backup manifest", error);
                }
                return downloadParts(manifest, output);
            } else {
                requireBinary(connection);
                try (InputStream input = connection.getInputStream()) {
                    copy(input, output, MAX_BYTES);
                }
                return null;
            }
        } finally {
            connection.disconnect();
        }
    }

    private String downloadParts(JSONObject manifest, OutputStream output) throws IOException {
        String transferId = manifest.optString("transferId");
        int parts = manifest.optInt("parts", -1);
        if (!UUID.matcher(transferId).matches() || parts < 1 || parts > MAX_PARTS) {
            throw new IOException("Bad backup parts");
        }
        long remaining = MAX_BYTES;
        for (int part = 0; part < parts; part++) {
            HttpURLConnection connection = open(site.transferPart(transferId, part));
            try {
                requireBinary(connection);
                try (InputStream input = connection.getInputStream()) {
                    remaining -= copy(input, output, remaining);
                }
            } finally {
                connection.disconnect();
            }
        }
        return transferId;
    }

    void acknowledge(String transferId) {
        if (transferId == null || !UUID.matcher(transferId).matches()) return;
        try {
            HttpURLConnection connection = configure(site.transferPart(transferId, 0), 5000, 5000);
            try {
                connection.setRequestMethod("DELETE");
                connection.setRequestProperty("Origin", site.origin());
                connection.getResponseCode();
            } finally {
                connection.disconnect();
            }
        } catch (IOException ignored) {
            // Server-side expiration also cleans up unacknowledged downloads.
        }
    }

    private HttpURLConnection open(String address) throws IOException {
        HttpURLConnection connection = configure(address, 15000, 60000);
        try {
            int status = connection.getResponseCode();
            if (status == HttpURLConnection.HTTP_OK) return connection;
            throw new IOException("Download request failed: " + status);
        } catch (IOException error) {
            connection.disconnect();
            throw error;
        }
    }

    private HttpURLConnection configure(String address, int connectTimeout, int readTimeout) throws IOException {
        if (!site.contains(address)) throw new IOException("Unexpected download origin");
        HttpURLConnection connection = connections.open(address);
        connection.setInstanceFollowRedirects(false);
        connection.setUseCaches(false);
        connection.setConnectTimeout(connectTimeout);
        connection.setReadTimeout(readTimeout);
        connection.setRequestProperty("User-Agent", userAgent);
        if (cookie != null && !cookie.isEmpty()) connection.setRequestProperty("Cookie", cookie);
        return connection;
    }

    private static void requireBinary(HttpURLConnection connection) throws IOException {
        String type = connection.getContentType();
        if (type == null) throw new IOException("Missing backup content type");
        String mime = type.split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
        if (!"application/octet-stream".equals(mime) && !"application/zip".equals(mime)) {
            throw new IOException("Unexpected backup content type");
        }
    }

    private static long copy(InputStream input, OutputStream output, long limit) throws IOException {
        long length = 0;
        byte[] buffer = new byte[32768];
        int count;
        while ((count = input.read(buffer)) != -1) {
            if (Thread.currentThread().isInterrupted()) throw new IOException("Download cancelled");
            length += count;
            if (length > limit) throw new IOException("Backup is too large");
            output.write(buffer, 0, count);
        }
        if (length == 0) throw new IOException("Empty backup response");
        return length;
    }

    @FunctionalInterface
    interface ConnectionFactory {
        HttpURLConnection open(String address) throws IOException;
    }
}
