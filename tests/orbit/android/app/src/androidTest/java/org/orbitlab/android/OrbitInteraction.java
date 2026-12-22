package org.orbitlab.android;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

import java.io.OutputStream;
import java.util.ArrayList;
import java.util.function.BooleanSupplier;

// The controls and reopen phases drive actual views. The HTTPS phase calls
// the debug-only JNI entry point in the installed app without starting its UI.
public final class OrbitInteraction extends Instrumentation {
    private String phase;
    private Bundle arguments;
    private Activity activity;
    private final ArrayList<String> steps = new ArrayList<>();

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        arguments = args;
        phase = args.getString("phase", "");
        start();
    }

    private View find(View view, String prefix) {
        if (!view.isShown()) return null;
        if (view instanceof TextView && ((TextView) view).getText().toString().startsWith(prefix))
            return view;
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); ++i) {
                View result = find(group.getChildAt(i), prefix);
                if (result != null) return result;
            }
        }
        return null;
    }

    private void await(String name, BooleanSupplier probe) {
        long end = SystemClock.uptimeMillis() + 12000;
        boolean[] ready = {false};
        do {
            runOnMainSync(() -> ready[0] = probe.getAsBoolean());
            if (ready[0]) {
                steps.add(name);
                return;
            }
            SystemClock.sleep(60);
        } while (SystemClock.uptimeMillis() < end);
        throw new AssertionError("Timeout waiting for " + name);
    }

    private View label(String text) {
        return find(activity.getWindow().getDecorView(), text);
    }

    private void tally(int expected) {
        String text = "Tally   " + expected + " / 999";
        await(text, () -> activity.hasWindowFocus() && label(text) != null);
    }

    private void tap(String name) {
        Rect bounds = new Rect();
        await("tap " + name, () -> {
            View button = label(name);
            return button != null && button.isEnabled() && button.getGlobalVisibleRect(bounds);
        });
        long down = SystemClock.uptimeMillis();
        for (int action : new int[]{MotionEvent.ACTION_DOWN, MotionEvent.ACTION_UP}) {
            MotionEvent event = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action,
                    bounds.centerX(), bounds.centerY(), 0);
            event.setSource(InputDevice.SOURCE_TOUCHSCREEN);
            try { sendPointerSync(event); } finally { event.recycle(); }
        }
    }

    private void key(int code) {
        sendKeyDownUpSync(code);
        steps.add(KeyEvent.keyCodeToString(code));
    }

    private void exercise() {
        tally(0);
        tap("Add"); tally(1);
        tap("Add"); tally(2);
        tap("Undo"); tally(1);
        tap("Reset"); tally(0);
        tap("Add"); tally(1);
        key(KeyEvent.KEYCODE_R); tally(0);
        // Follow the real focus order to Add, then activate it from the keyboard.
        for (int n = 0; n < 8; ++n) {
            key(KeyEvent.KEYCODE_TAB);
            boolean[] focused = {false};
            runOnMainSync(() -> focused[0] = label("Add") != null && label("Add").isFocused());
            if (focused[0]) break;
        }
        await("Add focused", () -> label("Add") != null && label("Add").isFocused());
        key(KeyEvent.KEYCODE_ENTER); tally(1);
        tap("Run all tests");
        await("measuring", () -> label("Cancel") != null);
        tap("Add"); tally(2);
        key(KeyEvent.KEYCODE_T);
        await("cancelled", () -> label("Run all tests") != null && label("Cancel") == null);
        tally(2);
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        int code = Activity.RESULT_CANCELED;
        try {
            if ("https".equals(phase)) {
                int port = Integer.parseInt(arguments.getString("port", ""));
                String name = arguments.getString("identity", "");
                byte[] authority = android.util.Base64.decode(arguments.getString("authority", ""),
                        android.util.Base64.URL_SAFE | android.util.Base64.NO_WRAP);
                String verdict = HttpsProbe.exchange(port, name, authority);
                if (verdict == null) throw new AssertionError("Invalid probe input");
                result.putString("identity", name);
                result.putInt("port", port);
                result.putString("https", verdict);
                code = Activity.RESULT_OK;
                return;
            }
            Intent intent = new Intent(getTargetContext(), MainActivity.class);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
            activity = startActivitySync(intent);
            if ("controls".equals(phase)) exercise();
            else if ("reopen".equals(phase)) tally(2);
            else throw new IllegalArgumentException("Expected controls or reopen");
            Bitmap frame = getUiAutomation().takeScreenshot();
            if (frame == null) throw new AssertionError("Missing frame");
            try (OutputStream output = getTargetContext().openFileOutput(phase + ".png", 0)) {
                if (!frame.compress(Bitmap.CompressFormat.PNG, 100, output))
                    throw new AssertionError("Unable to save frame");
            } finally { frame.recycle(); }
            runOnMainSync(activity::finish);
            await("closed", activity::isDestroyed);
            result.putString("orbit", phase + " passed");
            code = Activity.RESULT_OK;
        } catch (Throwable failure) {
            result.putString("failure", android.util.Log.getStackTraceString(failure));
        } finally {
            result.putString("steps", String.join(" | ", steps));
            result.putInt("pid", android.os.Process.myPid());
            finish(code, result);
        }
    }
}
