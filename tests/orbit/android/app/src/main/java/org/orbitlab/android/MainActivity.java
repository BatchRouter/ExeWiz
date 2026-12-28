package org.orbitlab.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.widget.Toast;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import org.json.JSONArray;
import org.json.JSONObject;
import org.json.JSONException;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Typeface;
import android.opengl.GLES30;
import android.opengl.GLSurfaceView;
import android.opengl.GLUtils;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.IOException;
import java.io.InputStream;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;

public final class MainActivity extends Activity implements GLSurfaceView.Renderer {
    static { System.loadLibrary("orbit"); }
    private static native void initialize(AssetManager assets, int texture, int saved, boolean start, int seed, int jobs, String cache);
    private static native byte[] results();
    private static native int action(int event);
    private static native String render(int width, int height);

    private static final String TAG = "OrbitLab";
    private static final int MINT = 0xff73e2cf, INK = 0xffeff5ff, BG = 0xff0b1221;
    private GLSurfaceView surface;
    private TextView tally, metrics, driver;
    private Button run;
    private volatile int count;
    private boolean ready, auto, recorded;
    private byte[] exportData;
    private static final int EXPORT_JSON = 61;
    private int width, height;

    private int dp(int units) {
        return Math.round(getResources().getDisplayMetrics().density * units);
    }

    private TextView label(String name, int size, int color) {
        TextView view = new TextView(this);
        view.setText(name);
        view.setTextColor(color);
        view.setTextSize(size);
        view.setGravity(Gravity.CENTER_VERTICAL);
        return view;
    }

    private Button control(String name, int event, boolean primary) {
        Button button = new Button(this);
        button.setText(name);
        button.setAllCaps(false);
        button.setTextSize(15);
        button.setTextColor(primary ? BG : INK);
        button.setBackgroundTintList(android.content.res.ColorStateList.valueOf(
                primary ? MINT : 0xff304562));
        button.setOnClickListener(v -> send(event));
        return button;
    }

    private void send(int event) {
        surface.queueEvent(() -> {
            if (!ready) return;
            int next = action(event);
            if (next != count) {
                count = next;
                getPreferences(MODE_PRIVATE).edit().putInt("count", count).apply();
            }
        });
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        count = saved == null ? getPreferences(MODE_PRIVATE).getInt("count", 0) : saved.getInt("count");
        auto = saved == null && getIntent().getBooleanExtra("selfTest", false);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft() + dp(14),
                    insets.getSystemWindowInsetTop() + dp(6),
                    insets.getSystemWindowInsetRight() + dp(14),
                    insets.getSystemWindowInsetBottom() + dp(6));
            return insets;
        });
        LinearLayout header = new LinearLayout(this);
        TextView title = label("Orbit Lab", 25, INK);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        header.addView(title, new LinearLayout.LayoutParams(0, dp(54), 1));
        run = control("Run all tests", 2, true);
        header.addView(run, new LinearLayout.LayoutParams(dp(145), dp(54)));
        root.addView(header);

        surface = new GLSurfaceView(this);
        surface.setContentDescription("Rotating cube and moving planet");
        surface.setEGLContextClientVersion(3);
        surface.setRenderer(this);
        root.addView(surface, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        tally = label("Loading scene…", 22, INK);
        tally.setPadding(0, dp(6), 0, dp(2));
        root.addView(tally);
        LinearLayout buttons = new LinearLayout(this);
        buttons.addView(control("Add", 1, false), new LinearLayout.LayoutParams(0, dp(50), 1));
        buttons.addView(control("Undo", -1, false), new LinearLayout.LayoutParams(0, dp(50), 1));
        buttons.addView(control("Reset", 0, false), new LinearLayout.LayoutParams(0, dp(50), 1));
        Button details = control("Results", 0, false);
        details.setOnClickListener(v -> surface.queueEvent(() -> {
            if (!ready) return;
            final byte[] data = results();
            runOnUiThread(() -> showResults(data));
        }));
        buttons.addView(details, new LinearLayout.LayoutParams(0, dp(50), 1.25f));
        root.addView(buttons);
        metrics = label("Waiting for OpenGL ES", 15, MINT);
        metrics.setMinLines(2);
        root.addView(metrics);
        driver = label("Native C++  /  OpenGL ES 3", 12, 0xffa8bad4);
        driver.setMaxLines(2);
        root.addView(driver);
        setContentView(root);
    }

    private void showResults(byte[] data) {
        if (isFinishing() || data == null) return;
        try {
            JSONArray rows = new JSONObject(new String(data, StandardCharsets.UTF_8)).getJSONArray("cases");
            String[] lines = new String[rows.length()];
            for (int i = 0; i < rows.length(); ++i) {
                JSONObject row = rows.getJSONObject(i);
                lines[i] = row.getString("id") + "   " + row.getString("name") + "   " + row.getString("status")
                        + "\n" + row.getString("observed");
            }
            new AlertDialog.Builder(this).setTitle("Orbit Lab results")
                .setItems(lines, null).setNegativeButton("Close", null)
                .setPositiveButton("Export JSON", (dialog, which) -> {
                    exportData = data;
                    Intent create = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                        .addCategory(Intent.CATEGORY_OPENABLE).setType("application/json")
                        .putExtra(Intent.EXTRA_TITLE, "Orbit-results.json");
                    startActivityForResult(create, EXPORT_JSON);
                }).show();
        } catch (JSONException error) {
            Toast.makeText(this, "Malformed result report", Toast.LENGTH_LONG).show();
        }
    }

    @Override protected void onActivityResult(int request, int code, Intent result) {
        super.onActivityResult(request, code, result);
        if (request != EXPORT_JSON) return;
        final byte[] bytes = exportData;
        exportData = null;
        if (code != RESULT_OK || result == null || result.getData() == null) return;
        if (bytes == null) {
            Toast.makeText(this, "Reopen Results to export this run", Toast.LENGTH_LONG).show();
            return;
        }
        try (OutputStream out = getContentResolver().openOutputStream(result.getData(), "wt")) {
            if (out == null) throw new IOException("No output stream");
            out.write(bytes);
        } catch (IOException | SecurityException error) {
            Toast.makeText(this, "Could not save report", Toast.LENGTH_LONG).show();
        }
    }

    @Override public void onSaveInstanceState(Bundle out) {
        out.putInt("count", count);
        super.onSaveInstanceState(out);
    }
    @Override protected void onPause() {
        surface.onPause();
        super.onPause();
    }
    @Override protected void onResume() {
        super.onResume();
        surface.onResume();
    }

    @Override public boolean onKeyDown(int key, KeyEvent event) {
        switch (key) {
            case KeyEvent.KEYCODE_DPAD_RIGHT: send(1); return true;
            case KeyEvent.KEYCODE_DPAD_LEFT: send(-1); return true;
            case KeyEvent.KEYCODE_R: send(0); return true;
            case KeyEvent.KEYCODE_T: send(2); return true;
            case KeyEvent.KEYCODE_ESCAPE: finish(); return true;
            default: return super.onKeyDown(key, event);
        }
    }

    private int uploadPlanet() throws IOException {
        BitmapFactory.Options bounds = new BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        try (InputStream input = getAssets().open("planet.png")) {
            BitmapFactory.decodeStream(input, null, bounds);
        }
        if (bounds.outWidth != 64 || bounds.outHeight != 64 || !"image/png".equals(bounds.outMimeType))
            throw new IOException("Expected a 64 by 64 planet texture");
        Bitmap image;
        try (InputStream input = getAssets().open("planet.png")) {
            image = BitmapFactory.decodeStream(input);
        }
        if (image == null || image.getWidth() != 64 || image.getHeight() != 64)
            throw new IOException("Invalid planet.png");
        int[] texture = new int[1];
        GLES30.glGenTextures(1, texture, 0);
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, texture[0]);
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR);
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR);
        GLUtils.texImage2D(GLES30.GL_TEXTURE_2D, 0, image, 0);
        image.recycle();
        if (GLES30.glGetError() != GLES30.GL_NO_ERROR) throw new IOException("Texture upload failed");
        return texture[0];
    }

    private void failed(Exception error) {
        ready = false;
        Log.e(TAG, "ORBIT_LAB_RESULT status=FAIL passed=0 failed=1 untested=3 reason=" + error);
        runOnUiThread(() -> {
            tally.setText("Scene unavailable");
            metrics.setTextColor(Color.rgb(255, 171, 120));
            metrics.setText(error.getMessage());
            run.setEnabled(false);
        });
    }

    @Override public void onSurfaceCreated(GL10 unused, EGLConfig config) {
        try {
            initialize(getAssets(), uploadPlanet(), count, auto,
                       getIntent().getIntExtra("seed", 42), getIntent().getIntExtra("jobs", 0),
                       getCacheDir().getAbsolutePath());
            auto = false;
            ready = true;
        } catch (IOException | RuntimeException error) {
            failed(error);
        }
    }

    @Override public void onSurfaceChanged(GL10 unused, int w, int h) {
        width = w;
        height = h;
    }

    @Override public void onDrawFrame(GL10 unused) {
        if (!ready || width <= 0 || height <= 0) return;
        try {
            String status = render(width, height);
            if (status == null) return;
            String[] lines = status.split("\\n", 5);
            if ("running".equals(lines[4])) recorded = false;
            if ("done".equals(lines[4]) && !recorded) {
                try (OutputStream output = openFileOutput("orbit-results.json", MODE_PRIVATE)) {
                    output.write(results());
                    recorded = true;
                } catch (IOException error) {
                    Log.e(TAG, "Cannot store report", error);
                }
                if (recorded) Log.i(TAG, "ORBIT_SUITE_EXPORTED");
            }
            runOnUiThread(() -> {
                tally.setText("Tally   " + lines[0]);
                metrics.setText(lines[1] + "\n" + lines[2]);
                driver.setText("Native C++  /  GLES 3  /  " + lines[3]);
                boolean measuring = "running".equals(lines[4]);
                run.setText(measuring ? "Cancel" : "Run all tests");
            });
        } catch (RuntimeException error) {
            failed(error);
        }
    }
}
