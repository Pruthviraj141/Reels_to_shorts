package com.reelbridge.app;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.widget.Toast;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class ShareReceiverActivity extends Activity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        handleShareIntent(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleShareIntent(intent);
    }

    private void handleShareIntent(Intent intent) {
        if (intent == null) {
            finish();
            return;
        }

        String action = intent.getAction();
        String type = intent.getType();

        if (Intent.ACTION_SEND.equals(action) && type != null && type.startsWith("text/")) {
            String sharedText = intent.getStringExtra(Intent.EXTRA_TEXT);
            if (sharedText == null || sharedText.trim().isEmpty()) {
                sharedText = intent.getStringExtra(Intent.EXTRA_SUBJECT);
            }

            if (sharedText != null && !sharedText.trim().isEmpty()) {
                String extractedUrl = extractUrl(sharedText);
                if (extractedUrl != null && isInstagramUrl(extractedUrl)) {
                    // Save to SharedPreferences for React NativeBridge
                    SharedPreferences prefs = NativeBridgePlugin.getPrefs(this);
                    prefs.edit()
                        .putString(NativeBridgePlugin.KEY_PENDING_URL, extractedUrl)
                        .putString(NativeBridgePlugin.KEY_PENDING_TEXT, sharedText)
                        .apply();

                    Toast.makeText(this, "Reel detected! Opening ReelBridge...", Toast.LENGTH_SHORT).show();

                    // Launch MainActivity
                    Intent launchIntent = new Intent(this, MainActivity.class);
                    launchIntent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
                    launchIntent.putExtra(NativeBridgePlugin.KEY_PENDING_URL, extractedUrl);
                    launchIntent.putExtra(NativeBridgePlugin.KEY_PENDING_TEXT, sharedText);
                    startActivity(launchIntent);
                    finish();
                    return;
                } else if (extractedUrl != null) {
                    Toast.makeText(this, "ReelBridge currently supports Instagram Reels", Toast.LENGTH_LONG).show();
                }
            }
        }

        finish();
    }

    private String extractUrl(String text) {
        Pattern pattern = Pattern.compile(
            "(https?://[a-zA-Z0-9+&@#/%?=~_|!:,.;]*[a-zA-Z0-9+&@#/%=~_|])",
            Pattern.CASE_INSENSITIVE
        );
        Matcher matcher = pattern.matcher(text);
        if (matcher.find()) {
            String url = matcher.group(1);
            if (url != null) {
                return url.replaceAll("[.,!?;:)>]+$", "");
            }
        }
        return null;
    }

    private boolean isInstagramUrl(String url) {
        String lower = url.toLowerCase();
        return lower.contains("instagram.com/reel/") || lower.contains("instagram.com/p/") || lower.contains("instagram.com/share/");
    }
}

