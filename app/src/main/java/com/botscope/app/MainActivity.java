package com.botscope.app;

import android.Manifest;
import android.app.Activity;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import androidx.activity.OnBackPressedCallback;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

public class MainActivity extends AppCompatActivity {
    private static final String APP_URL = "http://127.0.0.1:" + BotScopeService.PORT;
    private WebView webView;
    private LinearLayout splashBox;
    private TextView statusText, errorLogView;
    private ScrollView errorScroll;
    private Button retryBtn, copyBtn;
    private ProgressBar spinner;
    private ValueCallback<Uri[]> filePathCallback;
    private ActivityResultLauncher<Intent> filePickerLauncher;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean pageLoaded = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(Color.parseColor("#0B1020"));
        getWindow().setNavigationBarColor(Color.parseColor("#0B1020"));
        setupFilePicker();
        buildUi();
        if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this, new String[]{Manifest.permission.POST_NOTIFICATIONS}, 201);
        }
        startEngine();
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (webView != null && webView.canGoBack()) webView.goBack();
                else moveTaskToBack(true);
            }
        });
    }

    private void setupFilePicker() {
        filePickerLauncher = registerForActivityResult(new ActivityResultContracts.StartActivityForResult(), res -> {
            if (filePathCallback == null) return;
            Uri[] out = null;
            if (res.getResultCode() == Activity.RESULT_OK && res.getData() != null) {
                Intent d = res.getData();
                if (d.getClipData() != null) {
                    ClipData cd = d.getClipData();
                    out = new Uri[cd.getItemCount()];
                    for (int i = 0; i < cd.getItemCount(); i++) out[i] = cd.getItemAt(i).getUri();
                } else if (d.getData() != null) {
                    out = new Uri[]{d.getData()};
                }
            }
            filePathCallback.onReceiveValue(out);
            filePathCallback = null;
        });
    }
    private void buildUi() {
        int bg = Color.parseColor("#0B1020");
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(bg);

        webView = new WebView(this);
        webView.setBackgroundColor(bg);
        webView.setVisibility(View.INVISIBLE);
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setDatabaseEnabled(true);
        ws.setAllowFileAccess(true);
        ws.setAllowContentAccess(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {
                Uri u = req.getUrl();
                String h = u.getHost() != null ? u.getHost() : "";
                if (h.equals("127.0.0.1") || h.equals("localhost")) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception ignored) {}
                return true;
            }
            @Override
            public void onPageFinished(WebView v, String url) {
                webView.setVisibility(View.VISIBLE);
                splashBox.setVisibility(View.GONE);
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = cb;
                try { filePickerLauncher.launch(p.createIntent()); return true; }
                catch (Exception e) { filePathCallback = null; return false; }
            }
        });

        splashBox = new LinearLayout(this);
        splashBox.setOrientation(LinearLayout.VERTICAL);
        splashBox.setGravity(Gravity.CENTER);
        splashBox.setPadding(48, 48, 48, 48);
        splashBox.setBackgroundColor(bg);

        TextView title = new TextView(this);
        title.setText("BotScope Pro");
        title.setTextColor(Color.parseColor("#F8FAFC"));
        title.setTextSize(26f);
        title.setGravity(Gravity.CENTER);

        statusText = new TextView(this);
        statusText.setText("Starting local Python engine...");
        statusText.setTextColor(Color.parseColor("#94A3B8"));
        statusText.setTextSize(14f);
        statusText.setPadding(0, 16, 0, 24);
        statusText.setGravity(Gravity.CENTER);

        spinner = new ProgressBar(this);
        errorScroll = new ScrollView(this);
        errorScroll.setVisibility(View.GONE);
        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 420);
        sp.setMargins(0, 20, 0, 16);
        errorScroll.setLayoutParams(sp);

        errorLogView = new TextView(this);
        errorLogView.setTextColor(Color.parseColor("#FCA5A5"));
        errorLogView.setTextSize(11f);
        errorLogView.setPadding(20, 20, 20, 20);
        errorLogView.setBackgroundColor(Color.parseColor("#161E31"));
        errorScroll.addView(errorLogView);

        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER);
        retryBtn = new Button(this);
        retryBtn.setText("Retry");
        retryBtn.setVisibility(View.GONE);
        retryBtn.setOnClickListener(v -> {
            errorScroll.setVisibility(View.GONE);
            retryBtn.setVisibility(View.GONE);
            copyBtn.setVisibility(View.GONE);
            spinner.setVisibility(View.VISIBLE);
            statusText.setText("Restarting engine...");
            startEngine();
        });
        copyBtn = new Button(this);
        copyBtn.setText("Copy Error");
        copyBtn.setVisibility(View.GONE);
        copyBtn.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("BotScopeError", errorLogView.getText()));
                Toast.makeText(this, "Error copied", Toast.LENGTH_SHORT).show();
            }
        });
        row.addView(retryBtn);
        row.addView(copyBtn);

        splashBox.addView(title);
        splashBox.addView(statusText);
        splashBox.addView(spinner);
        splashBox.addView(errorScroll);
        splashBox.addView(row);

        FrameLayout.LayoutParams mp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
        root.addView(webView, mp);
        root.addView(splashBox, mp);
        setContentView(root);
    }

    private void startEngine() {
        try { ContextCompat.startForegroundService(this, new Intent(this, BotScopeService.class)); } catch (Exception ignored) {}
        try {
            if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
            Python.getInstance().getModule("server_entry").callAttr("start_server", getFilesDir().getAbsolutePath(), BotScopeService.PORT);
        } catch (Exception e) { showBootError("Python Init Error:\n" + e.getMessage()); return; }
        pollReady();
    }

    private void pollReady() {
        handler.postDelayed(() -> {
            if (pageLoaded || isFinishing()) return;
            try {
                String st = Python.getInstance().getModule("server_entry").callAttr("get_status").toString();
                if ("ready".equals(st)) {
                    pageLoaded = true;
                    statusText.setText("Loading BotScope Pro...");
                    webView.loadUrl(APP_URL);
                } else if (st.startsWith("error:")) showBootError(st.substring(6));
                else pollReady();
            } catch (Exception e) { showBootError(e.toString()); }
        }, 300);
    }

    private void showBootError(String msg) {
        spinner.setVisibility(View.GONE);
        statusText.setText("Engine failed to start");
        errorLogView.setText(msg);
        errorScroll.setVisibility(View.VISIBLE);
        retryBtn.setVisibility(View.VISIBLE);
        copyBtn.setVisibility(View.VISIBLE);
    }
}
