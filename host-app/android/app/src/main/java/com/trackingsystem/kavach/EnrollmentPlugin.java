package com.trackingsystem.kavach;

import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.security.KeyPairGenerator;
import java.security.KeyStore;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;
import java.security.PrivateKey;
import java.security.PublicKey;

@CapacitorPlugin(name = "Enrollment")
public class EnrollmentPlugin extends Plugin {
    private static final String ALIAS = "kavach_device_key";

    @PluginMethod
    public void generateKeyPair(PluginCall call) {
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            if (!ks.containsAlias(ALIAS)) {
                KeyPairGenerator kpg = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore");
                KeyGenParameterSpec.Builder builder = new KeyGenParameterSpec.Builder(ALIAS,
                        KeyProperties.PURPOSE_SIGN | KeyProperties.PURPOSE_VERIFY)
                        .setAlgorithmParameterSpec(new ECGenParameterSpec("secp256r1"))
                        .setDigests(KeyProperties.DIGEST_SHA256);
                kpg.initialize(builder.build());
                kpg.generateKeyPair();
            }
            PublicKey pub = ks.getCertificate(ALIAS).getPublicKey();
            String pem = toPem(pub.getEncoded());
            JSObject ret = new JSObject();
            ret.put("publicKeyPem", pem);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("KEY_ERROR");
        }
    }

    @PluginMethod
    public void signNonce(PluginCall call) {
        String nonce = call.getString("nonce");
        if (nonce == null || nonce.isEmpty()) { call.reject("MISSING_NONCE"); return; }
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            PrivateKey pk = (PrivateKey) ks.getKey(ALIAS, null);
            Signature s = Signature.getInstance("SHA256withECDSA");
            s.initSign(pk);
            s.update(nonce.getBytes("UTF-8"));
            byte[] sig = s.sign();
            JSObject ret = new JSObject();
            ret.put("signature", Base64.encodeToString(sig, Base64.NO_WRAP));
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("SIGN_ERROR");
        }
    }

    @PluginMethod
    public void deleteKey(PluginCall call) {
        try {
            KeyStore ks = KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            if (ks.containsAlias(ALIAS)) ks.deleteEntry(ALIAS);
            call.resolve();
        } catch (Exception e) {
            call.reject("DELETE_ERROR");
        }
    }

    private String toPem(byte[] der) {
        String b64 = Base64.encodeToString(der, Base64.NO_WRAP);
        StringBuilder sb = new StringBuilder();
        sb.append("-----BEGIN PUBLIC KEY-----\n");
        for (int i = 0; i < b64.length(); i += 64) {
            sb.append(b64, i, Math.min(i + 64, b64.length())).append("\n");
        }
        sb.append("-----END PUBLIC KEY-----");
        return sb.toString();
    }
}
