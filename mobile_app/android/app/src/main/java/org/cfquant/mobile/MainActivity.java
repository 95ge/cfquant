package org.cfquant.mobile;

import android.os.Bundle;
import android.view.WindowManager;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(SessionVaultPlugin.class);
        registerPlugin(AppUpdaterPlugin.class);
        super.onCreate(savedInstanceState);
        // Keep account data and revealed project keys out of screenshots / recent-app previews.
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
    }
}
