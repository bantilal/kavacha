package com.trackingsystem.kavach;

import android.app.usage.UsageStats;
import android.app.usage.UsageStatsManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.BatteryManager;
import android.os.Build;
import android.provider.Settings;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.util.Calendar;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Phase 5 work-scope diagnostics.
 *
 * Returns only battery percent, network type, device model, OS version and DAILY foreground
 * seconds for packages on the SERVER-provided allow-list. It never returns personal package
 * names, message content, photos, contacts, keystrokes, location or passwords. Reader access
 * to usage stats is a normal Android Settings permission that the employee grants explicitly.
 */
@CapacitorPlugin(name = "Monitoring")
public class MonitoringPlugin extends Plugin {

    @PluginMethod
    public void diagnostics(PluginCall call) {
        JSObject result = new JSObject();
        Intent battery = getContext().registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (battery != null) {
            int level = battery.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
            int scale = battery.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
            if (level >= 0 && scale > 0) result.put("battery_pct", Math.round(level * 100f / scale));
        }
        result.put("network_type", networkType());
        result.put("device_model", Build.MODEL == null ? "" : Build.MODEL);
        result.put("os_version", Build.VERSION.RELEASE == null ? "" : Build.VERSION.RELEASE);
        call.resolve(result);
    }

    private String networkType() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getContext().getSystemService(Context.CONNECTIVITY_SERVICE);
            if (cm == null) return "unknown";
            Network network = cm.getActiveNetwork();
            if (network == null) return "offline";
            NetworkCapabilities caps = cm.getNetworkCapabilities(network);
            if (caps == null) return "unknown";
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) return "wifi";
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) return "cellular";
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) return "ethernet";
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)) return "vpn";
            return "other";
        } catch (SecurityException ex) {
            return "unknown";
        }
    }

    /** Never returns anything outside the server-approved package set. */
    @PluginMethod
    public void approvedUsage(PluginCall call) {
        com.getcapacitor.JSArray requested = call.getArray("packages");
        JSObject result = new JSObject();
        result.put("granted", false);
        if (requested == null || requested.length() == 0) {
            call.resolve(result);
            return;
        }
        Set<String> allowSet = new HashSet<>();
        for (int i = 0; i < requested.length(); i++) {
            String pkg = requested.optString(i, "");
            if (pkg != null && !pkg.isEmpty()) allowSet.add(pkg);
        }
        if (allowSet.isEmpty()) {
            call.resolve(result);
            return;
        }
        try {
            UsageStatsManager usm = (UsageStatsManager) getContext().getSystemService(Context.USAGE_STATS_SERVICE);
            if (usm == null) {
                call.resolve(result);
                return;
            }
            Calendar start = Calendar.getInstance();
            start.set(Calendar.HOUR_OF_DAY, 0);
            start.set(Calendar.MINUTE, 0);
            start.set(Calendar.SECOND, 0);
            start.set(Calendar.MILLISECOND, 0);
            List<UsageStats> stats = usm.queryUsageStats(UsageStatsManager.INTERVAL_DAILY,
                    start.getTimeInMillis(), System.currentTimeMillis());
            if (stats == null) {
                call.resolve(result);
                return;
            }
            Map<String, Integer> seconds = new HashMap<>();
            for (UsageStats s : stats) {
                String pkg = s.getPackageName();
                if (pkg == null || !allowSet.contains(pkg)) continue;
                long value = s.getTotalTimeInForeground() / 1000L;
                if (value < 0) value = 0;
                if (value > 86400) value = 86400;
                seconds.put(pkg, (int) value);
            }
            JSObject usage = new JSObject();
            for (Map.Entry<String, Integer> entry : seconds.entrySet()) usage.put(entry.getKey(), entry.getValue());
            result.put("granted", true);
            result.put("usage", usage);
        } catch (SecurityException | IllegalStateException ex) {
            // Usage access is opt-in; never surface personal app data when it is not granted.
            result.put("granted", false);
        }
        call.resolve(result);
    }

    @PluginMethod
    public void openUsageAccessSettings(PluginCall call) {
        try {
            Intent intent = new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(intent);
            call.resolve();
        } catch (Exception ex) {
            call.reject("USAGE_SETTINGS_UNAVAILABLE");
        }
    }
}
