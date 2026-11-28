package com.reelbridge.app;

import android.content.Context;
import android.content.SharedPreferences;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

@CapacitorPlugin(name = "NativeBridge")
public class NativeBridgePlugin extends Plugin {

    public static final String PREFS_NAME = "ReelBridgePrefs";
    public static final String KEY_PENDING_URL = "pending_share_url";
    public static final String KEY_PENDING_TEXT = "pending_share_text";
    public static final String KEY_API_BASE_URL = "api_base_url";
    public static final String DEFAULT_API_BASE = "https://18.215.164.180.sslip.io";

    public static SharedPreferences getPrefs(Context context) {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
    }

    @PluginMethod
    public void getPendingShare(PluginCall call) {
        SharedPreferences prefs = getPrefs(getContext());
        String url = prefs.getString(KEY_PENDING_URL, null);
        String text = prefs.getString(KEY_PENDING_TEXT, null);

        JSObject ret = new JSObject();
        ret.put("url", url);
        ret.put("sharedText", text);
        call.resolve(ret);
    }

    @PluginMethod
    public void clearPendingShare(PluginCall call) {
        SharedPreferences prefs = getPrefs(getContext());
        prefs.edit()
            .remove(KEY_PENDING_URL)
            .remove(KEY_PENDING_TEXT)
            .apply();
        call.resolve();
    }

    @PluginMethod
    public void getApiBaseUrl(PluginCall call) {
        SharedPreferences prefs = getPrefs(getContext());
        String url = prefs.getString(KEY_API_BASE_URL, DEFAULT_API_BASE);
        JSObject ret = new JSObject();
        ret.put("url", url);
        call.resolve(ret);
    }

    @PluginMethod
    public void setApiBaseUrl(PluginCall call) {
        String url = call.getString("url");
        if (url != null && !url.trim().isEmpty()) {
            String clean = url.trim();
            if (clean.endsWith("/")) {
                clean = clean.substring(0, clean.length() - 1);
            }
            getPrefs(getContext()).edit().putString(KEY_API_BASE_URL, clean).apply();
            call.resolve();
        } else {
            call.reject("Must provide valid URL");
        }
    }
}

