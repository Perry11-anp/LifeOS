package app.lifeos.mobile;

import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class SiteOriginTest {
    private final SiteOrigin site = new SiteOrigin("https://LifeOS.example:443/");

    @Test
    public void acceptsOnlyTheConfiguredHttpsOrigin() {
        assertEquals("https://lifeos.example/", site.home());
        assertTrue(site.contains("https://LifeOS.example:443/settings?tab=backup"));
        assertFalse(site.contains("https://lifeos.example.evil.test/settings"));
        assertFalse(site.contains("https://lifeos.example@other.test/settings"));
        assertFalse(site.contains("https://other.test@lifeos.example/settings"));
        assertFalse(site.contains("https://lifeos.example:444/settings"));
        assertFalse(site.contains("http://lifeos.example/settings"));
        assertFalse(site.contains("content://lifeos.example/settings"));
        assertFalse(site.contains("javascript:void(0)"));
    }

    @Test
    public void backupUsesTheKnownEndpointAndChunkPaths() {
        assertTrue(site.isBackup("https://lifeos.example/api/backup"));
        assertEquals("https://lifeos.example/api/backup",
                site.backupUrl("https://lifeos.example/api/backup?native=1"));
        assertFalse(site.isBackup("https://lifeos.example/api/backup?url=other.test"));
        assertFalse(site.isBackup("https://lifeos.example/api/backup/preview"));
        assertFalse(site.isBackup("https://lifeos.example/anything#/api/backup"));
        assertFalse(site.isBackup("https://other.test/api/backup"));
        assertEquals("https://lifeos.example/api/_transfers/00000000-0000-4000-8000-000000000000/2",
                site.transferPart("00000000-0000-4000-8000-000000000000", 2));
    }

    @Test
    public void androidReleaseEndpointUsesTheConfiguredOrigin() {
        assertEquals("https://lifeos.example/api/android/release", site.androidReleaseUrl(false));
        assertEquals("https://lifeos.example/api/android/release?download=1",
                site.androidReleaseUrl(true));
    }

    @Test(expected = IllegalArgumentException.class)
    public void rejectsAPathInTheConfiguredOrigin() {
        new SiteOrigin("https://lifeos.example/settings");
    }
}
