package com.trackingsystem.kavach;

import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;

import androidx.core.content.FileProvider;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Locale;

/**
 * Phase 6 in-app update helper.
 *
 * This plugin ONLY downloads the server-authorised APK, verifies its SHA-256 and opens the
 * Android installer screen. It deliberately does NOT call PackageInstaller or any silent
 * install API: the employee always completes the installation in the visible system UI.
 */
@CapacitorPlugin(name = "AppUpdate")
public class AppUpdatePlugin extends Plugin {
    private static final long MAX_APK_BYTES = 200L * 1024 * 1024;

    @PluginMethod
    public void prepareInstall(PluginCall call) {
        final String url = call.getString("url");
        final String expectedSha = call.getString("sha256");
        if (url == null || url.trim().isEmpty() || expectedSha == null || !expectedSha.matches("(?i)[0-9a-f]{64}")) {
            call.reject("INVALID_UPDATE_INPUT");
            return;
        }
        final String sha = expectedSha.toLowerCase(Locale.US);
        new Thread(() -> {
            File apk = null;
            try {
                URI uri = new URI(url);
                String scheme = uri.getScheme();
                String host = uri.getHost();
                boolean localDevHttp = "http".equals(scheme)
                        && ("10.0.2.2".equals(host) || "localhost".equals(host) || "127.0.0.1".equals(host));
                if (!"https".equals(scheme) && !localDevHttp) {
                    call.reject("UNSAFE_UPDATE_URL");
                    return;
                }

                File dir = new File(getContext().getCacheDir(), "updates");
                if (!dir.exists() && !dir.mkdirs()) {
                    call.reject("CACHE_UNAVAILABLE");
                    return;
                }
                apk = new File(dir, "kavach-update.apk");
                if (apk.exists() && !apk.delete()) {
                    call.reject("CACHE_UNAVAILABLE");
                    return;
                }

                HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(30000);
                conn.setInstanceFollowRedirects(true);
                conn.setRequestMethod("GET");
                int responseCode = conn.getResponseCode();
                if (responseCode < 200 || responseCode >= 300) {
                    conn.disconnect();
                    call.reject("DOWNLOAD_FAILED_" + responseCode);
                    return;
                }
                long total = 0;
                try (InputStream in = new BufferedInputStream(conn.getInputStream());
                     OutputStream out = new BufferedOutputStream(new FileOutputStream(apk))) {
                    byte[] buf = new byte[8192];
                    int n;
                    while ((n = in.read(buf)) != -1) {
                        total += n;
                        if (total > MAX_APK_BYTES) throw new IOException("APK too large");
                        out.write(buf, 0, n);
                    }
                } finally {
                    conn.disconnect();
                }
                if (total == 0) {
                    call.reject("EMPTY_UPDATE_FILE");
                    return;
                }

                String actual = sha256(apk);
                if (!actual.equalsIgnoreCase(sha)) {
                    if (apk.exists()) apk.delete();
                    call.reject("SHA256_MISMATCH");
                    return;
                }

                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                        && !getContext().getPackageManager().canRequestPackageInstalls()) {
                    Intent settings = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                            Uri.parse("package:" + getContext().getPackageName()));
                    settings.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    getContext().startActivity(settings);
                    JSObject ret = new JSObject();
                    ret.put("status", "permission_required");
                    ret.put("sha256", actual);
                    call.resolve(ret);
                    return;
                }

                Uri contentUri = FileProvider.getUriForFile(getContext(),
                        getContext().getPackageName() + ".fileprovider", apk);
                Intent install = new Intent(Intent.ACTION_VIEW);
                install.setDataAndType(contentUri, "application/vnd.android.package-archive");
                install.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                getContext().startActivity(install);

                JSObject ret = new JSObject();
                ret.put("status", "installer_opened");
                ret.put("sha256", actual);
                call.resolve(ret);
            } catch (Exception e) {
                if (apk != null && apk.exists()) apk.delete();
                call.reject("INSTALL_PREPARE_FAILED");
            }
        }, "kavach-update-download").start();
    }

    private String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buf = new byte[8192];
        int n;
        try (InputStream in = new BufferedInputStream(new java.io.FileInputStream(file))) {
            while ((n = in.read(buf)) != -1) digest.update(buf, 0, n);
        }
        StringBuilder sb = new StringBuilder();
        for (byte b : digest.digest()) sb.append(String.format("%02x", b & 0xff));
        return sb.toString();
    }
}
