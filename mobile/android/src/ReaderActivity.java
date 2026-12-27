package io.github.jerseysaboonacie_ctrl.aanbraille;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.PersistableBundle;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.*;
import android.widget.FrameLayout;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/** One local document. No remote navigation, Internet permission or JS reflection bridge. */
public final class ReaderActivity extends Activity {
    private static final String ORIGIN = "https://appassets.androidplatform.net";
    private static final String PAGE = ORIGIN + "/index.html";
    private static final int PICK = 20, CAMERA = 21, SAVE = 22;
    private final Map<String, Voice> voices = new HashMap<>();
    private WebView web;
    private WebMessagePort channel;
    private TextToSpeech tts;
    private PermissionRequest camera;
    private ValueCallback<Uri[]> picker;
    private String pendingExport;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout frame = new FrameLayout(this);
        // On Android 15 the content can extend beneath system bars and cutouts.
        if (android.os.Build.VERSION.SDK_INT >= 35) {
            frame.setOnApplyWindowInsetsListener((view, insets) -> {
                android.graphics.Insets safe = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        web = new WebView(this);
        frame.addView(web);
        setContentView(frame);
        if (android.os.Build.VERSION.SDK_INT >= 35) {
            // Edge-to-edge system icons sit over the light inset padding, even
            // when the user selects a dark theme inside the reader.
            frame.setBackgroundColor(android.graphics.Color.WHITE);
            WindowInsetsController bars = getWindow().getInsetsController();
            int light = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                      | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            if (bars != null) bars.setSystemBarsAppearance(light, light);
        }
        if (android.os.Build.VERSION.SDK_INT >= 33) {
            // Keep student work out of the recent-apps carousel.
            setRecentsScreenshotEnabled(false);
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::handleBack);
        }
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setGeolocationEnabled(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setBlockNetworkLoads(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        web.setWebChromeClient(new Chrome());
        web.setWebViewClient(new WebViewClient() {
            private boolean retried;

            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                // Only public, fixed destinations can open outside this document.
                String link = r.getUrl().toString();
                if (r.isForMainFrame() && r.hasGesture() && !r.isRedirect() && PAGE.equals(v.getUrl()) &&
                    ("https://github.com/jerseysaboonacie-ctrl/AanBraille/issues".equals(link) ||
                     "https://jerseysaboonacie-ctrl.github.io/AanBraille/privacy.html".equals(link) ||
                     "https://liblouis.io/".equals(link))) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl()).addCategory(Intent.CATEGORY_BROWSABLE));
                    } catch (ActivityNotFoundException | SecurityException e) {
                        notifyUser("เปิดลิงก์ไม่ได้ / No browser available");
                    }
                }
                return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                if (r.isForMainFrame() && PAGE.equals(r.getUrl().toString()) && "GET".equals(r.getMethod())) {
                    try {
                        return new WebResourceResponse("text/html", "utf-8", getAssets().open("index.html"));
                    } catch (IOException ignored) { }
                }
                return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden", null,
                    new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError error) {
                // Some system WebViews reject HTTP(S) before interception when
                // an app has no INTERNET permission. Use the same packaged data.
                if (retried || !r.isForMainFrame() || !PAGE.equals(r.getUrl().toString())) return;
                retried = true;
                new Thread(() -> {
                    try (InputStream html = getAssets().open("index.html")) {
                        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                        byte[] chunk = new byte[16384];
                        for (int n; (n = html.read(chunk)) != -1;) bytes.write(chunk, 0, n);
                        String page = bytes.toString("UTF-8");
                        runOnUiThread(() -> {
                            if (!isDestroyed() && !isFinishing())
                                v.loadDataWithBaseURL(PAGE, page, "text/html", "UTF-8", PAGE);
                        });
                    } catch (IOException e) {
                        notifyUser("เปิดแอปไม่ได้ / Could not load the reader");
                    }
                }, "reader-assets").start();
            }
            @Override public void onPageFinished(WebView v, String url) {
                if (!PAGE.equals(url) || isDestroyed()) return;
                if (channel != null) channel.close();
                WebMessagePort[] ports = v.createWebMessageChannel();
                channel = ports[0];
                WebMessagePort active = channel;
                channel.setWebMessageCallback(new WebMessagePort.WebMessageCallback() {
                    @Override public void onMessage(WebMessagePort from, WebMessage message) {
                        if (active == channel && PAGE.equals(web.getUrl())) receive(message.getData());
                    }
                });
                v.postWebMessage(new WebMessage("aan-local", new WebMessagePort[]{ports[1]}), Uri.parse(ORIGIN));
                sendVoices();
            }
        });
        tts = new TextToSpeech(this, status -> web.post(() -> {
            if (isDestroyed() || status != TextToSpeech.SUCCESS || tts == null) return;
            tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                @Override public void onStart(String id) {}
                @Override public void onDone(String id) { voiceResult(id, true); }
                @Override public void onError(String id) { voiceResult(id, false); }
            });
            Set<Voice> all = tts.getVoices();
            if (all != null) for (Voice voice : all) {
                String lang = voice.getLocale().getLanguage();
                Set<String> flags = voice.getFeatures();
                if (("th".equals(lang) || "en".equals(lang)) && !voice.isNetworkConnectionRequired()
                        && (flags == null || !flags.contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED))) {
                    voices.put(voice.getName(), voice);
                }
            }
            sendVoices();
        }));
        web.loadUrl(PAGE);
    }

    private final class Chrome extends WebChromeClient {
        @Override public void onPermissionRequest(PermissionRequest request) {
            String[] resources = request.getResources();
            Uri origin = request.getOrigin();
            if (!"https".equals(origin.getScheme()) || !"appassets.androidplatform.net".equals(origin.getEncodedAuthority())
                    || !PAGE.equals(web.getUrl()) || camera != null
                    || resources.length != 1 || !PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(resources[0])) {
                request.deny();
                return;
            }
            if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                request.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
            } else {
                camera = request;
                requestPermissions(new String[]{Manifest.permission.CAMERA}, CAMERA);
            }
        }

        @Override public void onPermissionRequestCanceled(PermissionRequest request) {
            if (camera == request) camera = null;
        }

        @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (picker != null || !PAGE.equals(v.getUrl())) {
                callback.onReceiveValue(null);
                return true;
            }
            boolean image = false;
            for (String type : params.getAcceptTypes()) if (type.startsWith("image/")) image = true;
            Intent open = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType(image ? "image/*" : "*/*");
            picker = callback;
            try { startActivityForResult(open, PICK); }
            catch (ActivityNotFoundException e) {
                picker = null;
                callback.onReceiveValue(null);
                notifyUser("เปิดไฟล์ไม่ได้ / File picker unavailable");
            }
            return true;
        }
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] grants) {
        super.onRequestPermissionsResult(code, permissions, grants);
        if (code == CAMERA && camera != null) {
            if (grants.length == 1 && grants[0] == PackageManager.PERMISSION_GRANTED && PAGE.equals(web.getUrl())) {
                camera.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
            } else camera.deny();
            camera = null;
        }
    }

    private void save(String name, String content) {
        if (pendingExport != null || !name.matches("thaibraille_worksheet_[0-9]+[.]brf|diamond-activity[.]csv|reviewed-samples[.]json")) return;
        String type = name.endsWith(".json") ? "application/json" : name.endsWith(".csv") ? "text/csv" : "application/octet-stream";
        pendingExport = content;
        Intent create = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(type).putExtra(Intent.EXTRA_TITLE, name);
        try { startActivityForResult(create, SAVE); }
        catch (ActivityNotFoundException e) {
            pendingExport = null;
            notifyUser("บันทึกไม่ได้ / Document picker unavailable");
        }
    }

    @Override protected void onActivityResult(int code, int status, Intent data) {
        super.onActivityResult(code, status, data);
        Uri uri = status == RESULT_OK && data != null ? data.getData() : null;
        int grant = code == PICK ? Intent.FLAG_GRANT_READ_URI_PERMISSION : Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
        boolean selected = uri != null && "content".equals(uri.getScheme()) &&
            checkUriPermission(uri, android.os.Process.myPid(), android.os.Process.myUid(), grant)
                 == PackageManager.PERMISSION_GRANTED;
        if (status == RESULT_OK && !selected) notifyUser("ไม่มีสิทธิ์ใช้ไฟล์นี้ / Cannot access this file");
        if (code == PICK && picker != null) {
            ValueCallback<Uri[]> callback = picker;
            picker = null;
            callback.onReceiveValue(selected ? new Uri[]{uri} : null);
        } else if (code == SAVE && pendingExport != null) {
            String content = pendingExport;
            pendingExport = null;
            if (selected) new Thread(() -> {
                try {
                    try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                        if (out == null) throw new IOException();
                        out.write(content.getBytes(StandardCharsets.UTF_8));
                    }
                    notifyUser("บันทึกแล้ว / Saved");
                } catch (IOException | RuntimeException e) {
                    notifyUser("บันทึกไม่ได้ / Could not save file");
                }
            }).start();
        }
    }

    private void notifyUser(String message) {
        runOnUiThread(() -> Toast.makeText(getApplicationContext(), message, Toast.LENGTH_LONG).show());
    }

    private void sendVoices() {
        if (channel == null) return;
        JSONArray list = new JSONArray();
        for (Voice voice : voices.values()) {
            Map<String, Object> item = new HashMap<>();
            item.put("name", voice.getName());
            item.put("lang", voice.getLocale().toLanguageTag());
            item.put("localService", true);
            item.put("quality", voice.getQuality());
            list.put(new JSONObject(item));
        }
        channel.postMessage(new WebMessage(list.toString()));
    }

    private void voiceResult(String id, boolean ok) {
        if (id == null || !id.matches("[0-9]+")) return;
        runOnUiThread(() -> {
            if (channel != null) channel.postMessage(new WebMessage((ok ? "end:" : "error:") + id));
        });
    }

    private void copy(String text, int id) {
        // Never read the clipboard. Do not expose student work in Android's
        // copy preview. Keep the IPC payload below the Binder transaction limit.
        boolean copied = false;
        if (hasWindowFocus() && !text.isEmpty() && text.length() <= 100000) {
            try {
                ClipData clip = ClipData.newPlainText("AanBraille", text);
                PersistableBundle flags = new PersistableBundle();
                flags.putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true);
                clip.getDescription().setExtras(flags);
                getSystemService(ClipboardManager.class).setPrimaryClip(clip);
                copied = true;
            } catch (RuntimeException ignored) { }
        }
        channel.postMessage(new WebMessage((copied ? "copied:" : "copy-failed:") + id));
    }

    private void receive(String data) {
        if (data == null || isFinishing()) return;
        try {
            JSONObject msg = new JSONObject(data);
            switch (msg.getString("action")) {
                case "copy": copy(msg.getString("text"), msg.getInt("id")); break;
                case "save": save(msg.getString("name"), msg.getString("text")); break;
                case "print":
                    PrintManager print = (PrintManager)getSystemService(PRINT_SERVICE);
                    if (print != null) print.print("AanBraille", web.createPrintDocumentAdapter("AanBraille"),
                        new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
                    else notifyUser("พิมพ์ไม่ได้ / Print service unavailable");
                    break;
                case "stop": if (tts != null) tts.stop(); break;
                case "speak":
                    Voice voice = voices.get(msg.getString("voice"));
                    String text = msg.getString("text");
                    String id = Integer.toString(msg.getInt("id"));
                    double rate = msg.getDouble("rate");
                    if (voice == null || tts == null || text.length() > 512 || rate < .5 || rate > 2 ||
                        tts.setVoice(voice) != TextToSpeech.SUCCESS ||
                        tts.setSpeechRate((float) rate) != TextToSpeech.SUCCESS ||
                        tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, id) != TextToSpeech.SUCCESS) {
                        voiceResult(id, false);
                    }
                    break;
            }
        } catch (JSONException ignored) { }
    }

    @Override public void onBackPressed() {
        handleBack();
    }

    private void handleBack() {
        web.evaluateJavascript("(function(){const dialog=document.querySelector('dialog[open]');" +
            "if(dialog){dialog.close();return true;}" +
            "if(document.querySelector('#feedbackModal:not(.hidden)')){closeFeedbackModal();return true;}" +
            "if(!document.getElementById('cameraModal').classList.contains('hidden')){closeCameraModal();return true;}" +
            "if(!document.getElementById('importModal').classList.contains('hidden')){closeImportModal();return true;}" +
            "if(currentView!=='studio'){switchView('studio');return true;}return false;})()", consumed -> {
                if (!"true".equals(consumed)) moveTaskToBack(true);
            });
    }

    @Override protected void onPause() {
        // A camera permission prompt can pause the Activity. Do not invalidate
        // the getUserMedia request while its permission is being considered.
        web.evaluateJavascript("if(typeof stopNarration==='function')stopNarration()", null);
        if (tts != null) tts.stop();
        web.onPause();
        super.onPause();
    }
    @Override protected void onStop() {
        if (camera == null) web.evaluateJavascript("if(typeof stopLiveCamera==='function')stopLiveCamera()", null);
        super.onStop();
    }
    @Override protected void onResume() {
        super.onResume();
        web.onResume();
    }
    @Override protected void onDestroy() {
        if (channel != null) { channel.close(); channel = null; }
        if (camera != null) camera.deny();
        if (picker != null) picker.onReceiveValue(null);
        if (tts != null) { tts.shutdown(); tts = null; }
        web.destroy();
        super.onDestroy();
    }
}
