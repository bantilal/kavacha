package com.trackingsystem.kavach;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.provider.Settings;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * Phase 8 remote-assist safety controls only.
 *
 * This plugin opens Android Settings, reports whether the employee has enabled the
 * Kavach Assist accessibility service, and shows a persistent, visible indicator while
 * a session is active. It never reads screen content, keystrokes, camera, microphone,
 * messages, contacts or location, and it never enables an OS permission by itself.
 */
@CapacitorPlugin(name = "RemoteAssist")
public class RemoteAssistPlugin extends Plugin {
    private static final String CHANNEL_ID = "kavach_assist_active";
    private static final int NOTIFICATION_ID = 8108;
    private static final int NOTIFICATION_PERMISSION_REQUEST = 8109;

    @PluginMethod
    public void openAccessibilitySettings(PluginCall call) {
        try {
            Intent intent = new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(intent);
            call.resolve();
        } catch (Exception ex) {
            call.reject("ACCESSIBILITY_SETTINGS_UNAVAILABLE");
        }
    }

    @PluginMethod
    public void isAccessibilityEnabled(PluginCall call) {
        JSObject result = new JSObject();
        result.put("enabled", accessibilityEnabled());
        call.resolve(result);
    }

    @PluginMethod
    public void showIndicator(PluginCall call) {
        Context ctx = getContext();
        boolean shown = true;
        boolean permissionRequired = false;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                && ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            permissionRequired = true;
            shown = false;
            try {
                getActivity().requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},
                        NOTIFICATION_PERMISSION_REQUEST);
            } catch (Exception ignored) {
                // In-app banner remains visible even if the prompt cannot be displayed.
            }
        }
        if (shown) {
            NotificationManager manager = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (manager != null) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    NotificationChannel channel = new NotificationChannel(
                            CHANNEL_ID, "Remote assist active", NotificationManager.IMPORTANCE_HIGH);
                    channel.setDescription("Visible indicator while a support session is active");
                    manager.createNotificationChannel(channel);
                }
                Intent open = new Intent(ctx, MainActivity.class);
                open.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
                int flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
                PendingIntent tap = PendingIntent.getActivity(ctx, 0, open, flags);
                String mode = call.getString("mode", "VIEW_ONLY");
                String text = "Kavach support session active (" + mode + "). Tap to review or stop.";
                Notification.Builder builder = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                        ? new Notification.Builder(ctx, CHANNEL_ID) : new Notification.Builder(ctx);
                builder.setSmallIcon(R.mipmap.ic_launcher)
                        .setContentTitle("Kavach support session active")
                        .setContentText(text)
                        .setContentIntent(tap)
                        .setOngoing(true)
                        .setAutoCancel(false)
                        .setOnlyAlertOnce(true);
                if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
                    builder.setPriority(Notification.PRIORITY_HIGH);
                }
                manager.notify(NOTIFICATION_ID, builder.build());
            } else {
                shown = false;
            }
        }
        JSObject result = new JSObject();
        result.put("shown", shown);
        result.put("permissionRequired", permissionRequired);
        call.resolve(result);
    }

    @PluginMethod
    public void hideIndicator(PluginCall call) {
        NotificationManager manager = (NotificationManager) getContext().getSystemService(Context.NOTIFICATION_SERVICE);
        if (manager != null) manager.cancel(NOTIFICATION_ID);
        call.resolve();
    }

    private boolean accessibilityEnabled() {
        try {
            int enabled = Settings.Secure.getInt(getContext().getContentResolver(),
                    Settings.Secure.ACCESSIBILITY_ENABLED, 0);
            if (enabled == 0) return false;
            String services = Settings.Secure.getString(getContext().getContentResolver(),
                    Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
            if (services == null) return false;
            String expected = getContext().getPackageName() + "/" + KavachAssistAccessibilityService.class.getName();
            for (String part : services.split(":")) {
                if (expected.equalsIgnoreCase(part.trim())) return true;
            }
            return false;
        } catch (Settings.SettingNotFoundException | RuntimeException ex) {
            return false;
        }
    }
}
