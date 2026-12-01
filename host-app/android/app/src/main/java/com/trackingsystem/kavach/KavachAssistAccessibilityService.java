package com.trackingsystem.kavach;

import android.accessibilityservice.AccessibilityService;
import android.view.accessibility.AccessibilityEvent;

/**
 * Consent signal for CONTROL sessions only. This service deliberately does not read,
 * store or transmit window content, text, keystrokes or any other screen data.
 */
public class KavachAssistAccessibilityService extends AccessibilityService {
    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        // Intentionally empty. Accessibility access is a user-controlled consent gate.
    }

    @Override
    public void onInterrupt() {
        // Intentionally empty.
    }
}
