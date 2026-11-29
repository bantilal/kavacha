package com.trackingsystem.kavach;

import com.getcapacitor.BridgeActivity;

import android.os.Bundle;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(EnrollmentPlugin.class);
        super.onCreate(savedInstanceState);
    }
}

