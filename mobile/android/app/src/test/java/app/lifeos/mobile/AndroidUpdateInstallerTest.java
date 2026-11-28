package app.lifeos.mobile;

import org.junit.Test;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class AndroidUpdateInstallerTest {
    @Test
    public void onlyAllowsHttpsGithubReleaseAssetDownloads() {
        assertTrue(AndroidUpdateInstaller.isAllowedDownloadUrl(
                "https://release-assets.githubusercontent.com/assets/lifeos.apk?token=temporary"));
        assertTrue(AndroidUpdateInstaller.isAllowedDownloadUrl(
                "https://RELEASE-ASSETS.GITHUBUSERCONTENT.COM:443/assets/lifeos.apk"));
        assertFalse(AndroidUpdateInstaller.isAllowedDownloadUrl(
                "http://release-assets.githubusercontent.com/assets/lifeos.apk"));
        assertFalse(AndroidUpdateInstaller.isAllowedDownloadUrl(
                "https://release-assets.githubusercontent.com.evil.example/assets/lifeos.apk"));
        assertFalse(AndroidUpdateInstaller.isAllowedDownloadUrl(
                "https://user@release-assets.githubusercontent.com/assets/lifeos.apk"));
        assertFalse(AndroidUpdateInstaller.isAllowedDownloadUrl(
                "https://attacker.example/assets/lifeos.apk"));
    }
}
