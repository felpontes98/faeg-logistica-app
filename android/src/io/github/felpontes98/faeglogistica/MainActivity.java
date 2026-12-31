package io.github.felpontes98.faeglogistica;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

/** A autenticação e os dados permanecem no navegador escolhido pelo usuário. */
public final class MainActivity extends Activity {
    private static final String URL = "https://faegsolucoes.streamlit.app/";
    private static final String CUSTOM_TABS = "android.support.customtabs.extra.";

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (!isTaskRoot() && Intent.ACTION_MAIN.equals(getIntent().getAction())
                && getIntent().hasCategory(Intent.CATEGORY_LAUNCHER)) {
            finish();
            return;
        }
        abrir();
    }

    private void abrir() {
        // Usar apenas a origem definida no pacote. Não copiar dados do Intent de entrada.
        Intent abrir = new Intent(Intent.ACTION_VIEW, Uri.parse(URL));
        abrir.addCategory(Intent.CATEGORY_BROWSABLE);
        // O protocolo Custom Tabs aceita uma sessão nula. Navegadores sem suporte
        // ainda podem tratar ACTION_VIEW como um link HTTPS normal.
        Bundle extras = new Bundle();
        extras.putBinder(CUSTOM_TABS + "SESSION", null);
        extras.putInt(CUSTOM_TABS + "TOOLBAR_COLOR", getColor(R.color.navy));
        extras.putInt(CUSTOM_TABS + "TITLE_VISIBILITY", 1);
        extras.putBoolean(CUSTOM_TABS + "ENABLE_URLBAR_HIDING", true);
        abrir.putExtras(extras);
        try {
            startActivity(abrir);
            finish();
        } catch (ActivityNotFoundException | SecurityException e) {
            new AlertDialog.Builder(this)
                .setTitle(R.string.app_name)
                .setMessage(R.string.falha)
                .setPositiveButton(R.string.tentar, (dialog, which) -> abrir())
                .setNegativeButton(R.string.fechar, (dialog, which) -> finish())
                .setOnCancelListener(dialog -> finish())
                .show();
        }
    }
}
