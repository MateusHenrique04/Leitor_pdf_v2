package com.lector.app.ui.theme

import androidx.compose.foundation.layout.Box
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import com.lector.app.data.ThemeMode

fun ThemeMode.label(): String = when (this) {
    ThemeMode.SYSTEM -> "Automático (sistema)"
    ThemeMode.LIGHT -> "Claro"
    ThemeMode.DARK -> "Escuro"
    ThemeMode.SEPIA -> "Sépia (Papel)"
    ThemeMode.OLED -> "Escuro OLED"
}

/**
 * Botão de três pontinhos da biblioteca: escolha do tema (a opção atual com ✓) e, se [onSyncLogin] e
 * [onSyncLogout] forem passados, a entrada e a saída da sincronização.
 */
@Composable
fun ThemeModeMenu(
    current: ThemeMode,
    onSelect: (ThemeMode) -> Unit,
    syncAccount: String? = null,
    onSyncLogin: (() -> Unit)? = null,
    onSyncLogout: (() -> Unit)? = null,
) {
    var open by remember { mutableStateOf(false) }
    Box {
        IconButton(onClick = { open = true }) {
            Icon(Icons.Default.MoreVert, contentDescription = "Menu")
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            ThemeMode.values().forEach { mode ->
                DropdownMenuItem(
                    text = { Text((if (mode == current) "✓  " else "     ") + mode.label()) },
                    onClick = {
                        open = false
                        onSelect(mode)
                    },
                )
            }
            if (onSyncLogin != null && onSyncLogout != null) {
                if (syncAccount == null) {
                    DropdownMenuItem(
                        text = { Text("Entrar na sincronização…") },
                        onClick = { open = false; onSyncLogin() },
                    )
                } else {
                    DropdownMenuItem(text = { Text("Conectado: $syncAccount") }, onClick = {}, enabled = false)
                    DropdownMenuItem(
                        text = { Text("Sair da sincronização") },
                        onClick = { open = false; onSyncLogout() },
                    )
                }
            }
        }
    }
}
