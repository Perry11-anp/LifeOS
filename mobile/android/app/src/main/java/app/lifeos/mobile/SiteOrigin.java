package app.lifeos.mobile;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;

final class SiteOrigin {
    private final String origin;
    private final String host;

    SiteOrigin(String value) {
        URI uri = parse(value);
        if (!isHttps(uri) || uri.getRawQuery() != null || uri.getRawFragment() != null
                || !(uri.getRawPath().isEmpty() || "/".equals(uri.getRawPath()))) {
            throw new IllegalArgumentException("Expected a LifeOS HTTPS origin");
        }
        host = uri.getHost().toLowerCase(Locale.ROOT);
        origin = "https://" + host;
    }

    String home() {
        return origin + "/";
    }

    String origin() {
        return origin;
    }

    boolean contains(String value) {
        URI uri = parse(value);
        return isHttps(uri) && host.equalsIgnoreCase(uri.getHost());
    }

    boolean isBackup(String value) {
        return backupUrl(value) != null;
    }

    String backupUrl(String value) {
        URI uri = parse(value);
        if (!isHttps(uri) || !host.equalsIgnoreCase(uri.getHost())
                || !"/api/backup".equals(uri.getRawPath()) || uri.getRawFragment() != null
                || (uri.getRawQuery() != null && !"native=1".equals(uri.getRawQuery()))) {
            return null;
        }
        return origin + "/api/backup";
    }

    String transferPart(String transferId, int part) {
        return origin + "/api/_transfers/" + transferId + "/" + part;
    }

    String androidReleaseUrl(boolean includeDownloadUrl) {
        return origin + "/api/android/release" + (includeDownloadUrl ? "?download=1" : "");
    }

    private static boolean isHttps(URI uri) {
        return uri != null && "https".equalsIgnoreCase(uri.getScheme()) && uri.getHost() != null
                && uri.getRawUserInfo() == null && (uri.getPort() == -1 || uri.getPort() == 443);
    }

    private static URI parse(String value) {
        if (value == null) return null;
        try {
            return new URI(value);
        } catch (URISyntaxException error) {
            return null;
        }
    }
}
