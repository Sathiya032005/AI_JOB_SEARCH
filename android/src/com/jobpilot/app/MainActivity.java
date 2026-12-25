package com.jobpilot.app;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.Menu;
import android.view.MenuItem;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Thin shell: shows the JobPilot server (running on your PC) in a full-screen WebView. */
public class MainActivity extends Activity {
    private static final int PICK_FILE = 1;
    private SharedPreferences prefs;
    private WebView web;
    private LinearLayout setup;
    private EditText urlBox;
    private TextView message;
    private ValueCallback<Uri[]> filePathCallback;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("jobpilot", MODE_PRIVATE);

        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        setup = buildSetupPanel();
        root.addView(setup, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setLoadWithOverviewMode(true);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                String saved = prefs.getString("url", "");
                Uri u = r.getUrl();
                if (saved.length() > 0 && u.getHost() != null && u.getHost().equals(Uri.parse(saved).getHost())) {
                    return false; // stays inside the app
                }
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception ignored) { }
                return true; // job postings and other sites open in the phone's browser
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    showSetup("Could not reach " + r.getUrl().getHost() + ".\nIs JobPilot running on your PC, and are the phone and PC on the same Wi-Fi?");
                }
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = cb;
                try {
                    startActivityForResult(p.createIntent(), PICK_FILE);
                } catch (Exception e) {
                    filePathCallback = null;
                    return false;
                }
                return true;
            }
        });

        String saved = prefs.getString("url", "");
        if (saved.length() > 0) {
            urlBox.setText(saved);
            openServer(saved);
        } else {
            showSetup(null);
        }
    }

    private LinearLayout buildSetupPanel() {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setBackgroundColor(Color.parseColor("#0a1330"));
        int pad = (int) (24 * getResources().getDisplayMetrics().density);
        l.setPadding(pad, pad * 2, pad, pad);

        TextView title = new TextView(this);
        title.setText("JobPilot");
        title.setTextSize(30);
        title.setTextColor(Color.WHITE);
        l.addView(title);

        TextView hint = new TextView(this);
        hint.setText("\nEnter the address of the PC running JobPilot, for example\nhttp://192.168.1.10:8000");
        hint.setTextColor(Color.parseColor("#b9c8f7"));
        l.addView(hint);

        urlBox = new EditText(this);
        urlBox.setHint("http://192.168.1.10:8000");
        urlBox.setInputType(InputType.TYPE_TEXT_VARIATION_URI);
        urlBox.setSingleLine(true);
        urlBox.setTextColor(Color.WHITE);
        urlBox.setHintTextColor(Color.parseColor("#6f80b5"));
        l.addView(urlBox, new LinearLayout.LayoutParams(-1, -2));

        message = new TextView(this);
        message.setTextColor(Color.parseColor("#ff9a9a"));
        message.setPadding(0, pad / 2, 0, pad / 2);
        l.addView(message);

        Button go = new Button(this);
        go.setText("Connect");
        go.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { connect(); }
        });
        l.addView(go, new LinearLayout.LayoutParams(-1, -2));
        return l;
    }

    private void connect() {
        String u = urlBox.getText().toString().trim();
        if (u.isEmpty()) { message.setText("Please enter the address."); return; }
        if (!u.startsWith("http://") && !u.startsWith("https://")) u = "http://" + u;
        if (u.endsWith("/")) u = u.substring(0, u.length() - 1);
        prefs.edit().putString("url", u).apply();
        urlBox.setText(u);
        openServer(u);
    }

    private void openServer(String u) {
        message.setText("");
        setup.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl(u + "/");
    }

    private void showSetup(String error) {
        message.setText(error == null ? "" : error);
        web.setVisibility(View.INVISIBLE);
        setup.setVisibility(View.VISIBLE);
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == PICK_FILE && filePathCallback != null) {
            filePathCallback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(res, data));
            filePathCallback = null;
        }
    }

    @Override
    public boolean onCreateOptionsMenu(Menu m) {
        m.add(0, 1, 0, "Change server");
        m.add(0, 2, 1, "Reload");
        return true;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem i) {
        if (i.getItemId() == 1) { showSetup(null); return true; }
        if (i.getItemId() == 2) { web.reload(); return true; }
        return super.onOptionsItemSelected(i);
    }

    @Override
    public void onBackPressed() {
        if (setup.getVisibility() != View.VISIBLE && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
