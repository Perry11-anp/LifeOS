package app.lifeos.mobile;

import org.junit.Test;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;

public final class BackupDownloaderTest {
    private static final String ORIGIN = "https://lifeos.example";
    private static final String BACKUP = ORIGIN + "/api/backup";
    private static final String TRANSFER_ID = "51fecb8d-7931-4f13-8d45-4144aa874b88";
    private static final String TRANSFER = ORIGIN + "/api/_transfers/" + TRANSFER_ID + "/";
    private final SiteOrigin site = new SiteOrigin(ORIGIN);

    @Test
    public void downloadsDirectBackupWithSameOriginCredentials() throws IOException {
        FakeConnection reply = new FakeConnection(BACKUP, 200, "application/octet-stream", "zip bytes", false);
        BackupDownloader downloader = new BackupDownloader(site, "session=selected-account", "LifeOSAndroid/1", address -> {
            assertEquals(BACKUP, address);
            return reply;
        });
        var output = new ByteArrayOutputStream();
        assertNull(downloader.download(BACKUP, output));
        assertEquals("zip bytes", new String(output.toByteArray(), StandardCharsets.UTF_8));
        assertEquals("session=selected-account", reply.getRequestProperty("Cookie"));
        assertFalse(reply.getInstanceFollowRedirects());
    }

    @Test
    public void assemblesPartsUsingSequentialSameOriginUrls() throws IOException {
        List<String> paths = new ArrayList<>();
        BackupDownloader downloader = new BackupDownloader(site, "session=selected-account", "LifeOSAndroid/1", address -> {
            paths.add(address);
            if (address.equals(BACKUP)) {
                return new FakeConnection(address, 200, "application/json",
                        "{\"transferId\":\"51fecb8d-7931-4f13-8d45-4144aa874b88\",\"parts\":2}", true);
            }
            return new FakeConnection(address, 200, "application/octet-stream",
                    address.endsWith("0") ? "first" : "second", false);
        });
        var output = new ByteArrayOutputStream();
        assertEquals(TRANSFER_ID, downloader.download(BACKUP, output));
        assertEquals("firstsecond", new String(output.toByteArray(), StandardCharsets.UTF_8));
        assertEquals(List.of(BACKUP, TRANSFER + "0", TRANSFER + "1"), paths);
    }

    @Test
    public void acknowledgesCompletedDownloadWithCookieAndOrigin() throws IOException {
        FakeConnection reply = new FakeConnection(TRANSFER + "0", 204, null, "", false);
        List<String> addresses = new ArrayList<>();
        var downloader = new BackupDownloader(site, "session=selected-account", "LifeOSAndroid/1", address -> {
            addresses.add(address);
            return reply;
        });
        downloader.acknowledge(null);
        downloader.acknowledge("https://other.test");
        downloader.acknowledge(TRANSFER_ID);
        assertEquals(List.of(TRANSFER + "0"), addresses);
        assertEquals("DELETE", reply.getRequestMethod());
        assertEquals(ORIGIN, reply.getRequestProperty("Origin"));
        assertEquals("session=selected-account", reply.getRequestProperty("Cookie"));
        assertFalse(reply.getInstanceFollowRedirects());
    }

    @Test
    public void rejectsRedirectsAndUntrustedTransferIdentifiers() throws IOException {
        FakeConnection redirect = new FakeConnection(BACKUP, 307, "text/html", "", false);
        var redirecting = new BackupDownloader(site, "session=selected-account", "LifeOSAndroid/1", address -> redirect);
        assertThrows(IOException.class, () -> redirecting.download(BACKUP, new ByteArrayOutputStream()));
        assertFalse(redirect.getInstanceFollowRedirects());

        List<String> addresses = new ArrayList<>();
        var invalid = new BackupDownloader(site, "session=selected-account", "LifeOSAndroid/1", address -> {
            addresses.add(address);
            return new FakeConnection(address, 200, "application/json",
                    "{\"transferId\":\"https://other.test\",\"parts\":2}", true);
        });
        assertThrows(IOException.class, () -> invalid.download(BACKUP, new ByteArrayOutputStream()));
        assertEquals(List.of(BACKUP), addresses);
    }

    private static final class FakeConnection extends HttpURLConnection {
        private final int status;
        private final String type;
        private final String content;
        private final boolean chunked;

        FakeConnection(String url, int status, String type, String content, boolean chunked) throws IOException {
            super(new URL(url));
            this.status = status;
            this.type = type;
            this.content = content;
            this.chunked = chunked;
        }

        @Override public int getResponseCode() { return status; }
        @Override public String getContentType() { return type; }
        @Override public String getHeaderField(String name) {
            return name.equals("X-LifeOS-Download") && chunked ? "chunked" : null;
        }
        @Override public InputStream getInputStream() {
            return new ByteArrayInputStream(content.getBytes(StandardCharsets.UTF_8));
        }
        @Override public void connect() { }
        @Override public void disconnect() { }
        @Override public boolean usingProxy() { return false; }
    }
}
