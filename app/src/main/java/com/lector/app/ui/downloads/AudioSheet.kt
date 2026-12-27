package com.lector.app.ui.downloads

import android.app.Application
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.BatteryChargingFull
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.CloudDownload
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Wifi
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.lector.app.data.HighlightColor
import com.lector.app.data.HighlightMode
import com.lector.app.data.LectorPrefs
import com.lector.app.data.audio.JobState
import com.lector.app.domain.Formatters
import com.lector.app.domain.Voices
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AudioSheet(bookId: String, onDismiss: () -> Unit, onTextDiagnostic: () -> Unit) {
    val app = LocalContext.current.applicationContext as Application
    val vm: DownloadsViewModel = viewModel(key = "audio-$bookId", factory = DownloadsViewModel.Factory(app, bookId))
    val ui by vm.ui.collectAsStateWithLifecycle()
    var confirmDelete by remember { mutableStateOf(false) }
    var confirmClearAll by remember { mutableStateOf(false) }
    val voiceBytes = ui.voiceBytes[ui.voice]

    val scope = rememberCoroutineScope()
    val prefs = remember { LectorPrefs(app) }
    val highlightMode by prefs.highlightMode.collectAsStateWithLifecycle(initialValue = HighlightMode.CHUNK_AND_WORD)
    val highlightColor by prefs.highlightColor.collectAsStateWithLifecycle(initialValue = HighlightColor.AMBER)

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
    ) {
        Column(
            Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 24.dp)
                .padding(bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // Header com ícone
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = Icons.AutoMirrored.Filled.VolumeUp,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(28.dp),
                )
                Spacer(Modifier.width(10.dp))
                Text(
                    text = "Áudio do Livro",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                )
            }

            // ---- Vozes ----
            Text(
                text = "Escolha a Voz para Narração & Download",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Voices.ALL.forEach { v ->
                VoiceCardOption(
                    selected = ui.voice == v.id,
                    onClick = { vm.selectVoice(v.id) },
                    onPreviewClick = { vm.playVoicePreview(v.id) },
                    isPreviewing = ui.previewingVoice == v.id,
                    title = v.label,
                    detail = ui.voiceBytes[v.id]?.let { "Áudio baixado: ${Formatters.bytes(it)}" },
                )
            }
            }

            HorizontalDivider(Modifier.padding(vertical = 4.dp))

            // ---- Modo de Grifo ----
            Text(
                text = "Modo de Grifo na Narração",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            ChoiceRow(
                selected = highlightMode == HighlightMode.CHUNK_AND_WORD,
                onClick = { scope.launch { prefs.setHighlightMode(HighlightMode.CHUNK_AND_WORD) } },
                label = "Trecho e Palavra (Grifa o trecho e a palavra lida)",
            )
            ChoiceRow(
                selected = highlightMode == HighlightMode.WORD_ONLY,
                onClick = { scope.launch { prefs.setHighlightMode(HighlightMode.WORD_ONLY) } },
                label = "Apenas Palavra (Grifo intenso somente na palavra atual)",
            )

            HorizontalDivider(Modifier.padding(vertical = 4.dp))

            // ---- Cor do Grifo ----
            Text(
                text = "Cor do Grifo",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
            ) {
                HighlightColor.entries.forEach { colorOpt ->
                    FilterChip(
                        selected = highlightColor == colorOpt,
                        onClick = { scope.launch { prefs.setHighlightColor(colorOpt) } },
                        label = { Text(colorOpt.label) },
                        leadingIcon = {
                            val badgeColor = when (colorOpt) {
                                HighlightColor.AMBER -> androidx.compose.ui.graphics.Color(0xFFFFA726)
                                HighlightColor.BLUE -> androidx.compose.ui.graphics.Color(0xFF42A5F5)
                                HighlightColor.GREEN -> androidx.compose.ui.graphics.Color(0xFF66BB6A)
                                HighlightColor.RED -> androidx.compose.ui.graphics.Color(0xFFEF5350)
                            }
                            Surface(
                                shape = CircleShape,
                                color = badgeColor,
                                modifier = Modifier.size(14.dp),
                            ) {}
                        },
                    )
                }
            }

            HorizontalDivider(Modifier.padding(vertical = 4.dp))

            // ---- Download Offline ----
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = Icons.Default.CloudDownload,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(22.dp),
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    text = "Baixar para Ouvir sem Internet",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
            }

            ChoiceRow(
                selected = ui.wholeBook,
                onClick = { vm.setWholeBook(true) },
                label = "Livro inteiro (${ui.totalPages} páginas)",
            )
            ChoiceRow(
                selected = !ui.wholeBook,
                onClick = { vm.setWholeBook(false) },
                label = "Intervalo de páginas",
            )
            if (!ui.wholeBook) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(
                        value = ui.fromText,
                        onValueChange = vm::setFrom,
                        label = { Text("Da página") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp),
                    )
                    OutlinedTextField(
                        value = ui.toText,
                        onValueChange = vm::setTo,
                        label = { Text("Até a página") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp),
                    )
                }
            }

            SwitchRow(
                label = "Baixar apenas via Wi-Fi",
                icon = Icons.Default.Wifi,
                checked = ui.wifiOnly,
                onChange = vm::setWifiOnly,
            )
            SwitchRow(
                label = "Baixar apenas carregando",
                icon = Icons.Default.BatteryChargingFull,
                checked = ui.chargingOnly,
                onChange = vm::setChargingOnly,
            )

            val e = ui.estimate
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerHigh,
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(
                    text = when {
                        e != null -> "Estimativa: ${e.chunks} trechos (~${Formatters.duration(e.audioSeconds)} de áudio, ~${Formatters.bytes(e.bytes)})"
                        ui.estimateError != null -> ui.estimateError!!
                        else -> "Calculando estimativa…"
                    },
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (e == null && ui.estimateError != null) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.padding(14.dp),
                )
            }

            JobSection(ui, vm)

            ui.message?.let {
                Text(
                    text = it,
                    color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodyMedium,
                )
            }

            // ---- Apagar Áudio Baixado ----
            if (voiceBytes != null) {
                HorizontalDivider(Modifier.padding(vertical = 4.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Áudio deste livro em disco: ${Formatters.bytes(voiceBytes)}",
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier.weight(1f),
                    )
                    Spacer(Modifier.width(8.dp))
                    OutlinedButton(
                        onClick = { confirmDelete = true },
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Icon(Icons.Default.Delete, contentDescription = null, modifier = Modifier.size(18.dp), tint = MaterialTheme.colorScheme.error)
                        Spacer(Modifier.width(6.dp))
                        Text("Apagar", color = MaterialTheme.colorScheme.error)
                    }
                }
            }

            // ---- Gerenciamento de Armazenamento Global ----
            if (ui.totalStorageBytes > 0) {
                HorizontalDivider(Modifier.padding(vertical = 4.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Espaço Total em Disco",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold,
                        )
                        Text(
                            text = "Todos os livros: ${Formatters.bytes(ui.totalStorageBytes)}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Spacer(Modifier.width(8.dp))
                    OutlinedButton(
                        onClick = { confirmClearAll = true },
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Icon(Icons.Default.Delete, contentDescription = null, modifier = Modifier.size(18.dp), tint = MaterialTheme.colorScheme.error)
                        Spacer(Modifier.width(6.dp))
                        Text("Limpar Tudo", color = MaterialTheme.colorScheme.error)
                    }
                }
            }

            HorizontalDivider(Modifier.padding(vertical = 4.dp))
            TextButton(
                onClick = { onDismiss(); onTextDiagnostic() },
                modifier = Modifier.align(Alignment.CenterHorizontally),
            ) {
                Text("Diagnóstico de Texto do Livro")
            }
        }
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Apagar o áudio baixado?") },
            text = { Text("O áudio baixado desta voz neste livro será removido. O arquivo original e o progresso não serão afetados.") },
            confirmButton = {
                TextButton(onClick = { vm.deleteAudio(); confirmDelete = false }) {
                    Text("Apagar", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("Cancelar") } },
        )
    }

    if (confirmClearAll) {
        AlertDialog(
            onDismissRequest = { confirmClearAll = false },
            title = { Text("Limpar todo o armazenamento de áudios?") },
            text = { Text("Todos os arquivos de áudio baixados de todos os livros serão removidos do dispositivo.") },
            confirmButton = {
                TextButton(onClick = { vm.clearAllAudioCaches(); confirmClearAll = false }) {
                    Text("Limpar Tudo", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = { TextButton(onClick = { confirmClearAll = false }) { Text("Cancelar") } },
        )
    }
}

@Composable
private fun VoiceCardOption(
    selected: Boolean,
    onClick: () -> Unit,
    onPreviewClick: (() -> Unit)? = null,
    isPreviewing: Boolean = false,
    title: String,
    detail: String? = null,
) {
    Card(
        onClick = onClick,
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(
            containerColor = if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceContainer,
        ),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RadioButton(selected = selected, onClick = null)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.bodyLarge,
                    fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
                    color = if (selected) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurface,
                )
                if (detail != null) {
                    Spacer(Modifier.height(2.dp))
                    Text(
                        text = detail,
                        style = MaterialTheme.typography.labelMedium,
                        color = if (selected) MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.8f) else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            if (onPreviewClick != null) {
                OutlinedButton(
                    onClick = onPreviewClick,
                    enabled = !isPreviewing,
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.padding(end = 6.dp),
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.VolumeUp,
                        contentDescription = "Ouvir Prévia",
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(Modifier.width(4.dp))
                    Text(if (isPreviewing) "Tocando…" else "Prévia", style = MaterialTheme.typography.labelMedium)
                }
            }
            if (detail != null) {
                Icon(
                    imageVector = Icons.Default.CheckCircle,
                    contentDescription = "Baixado",
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(20.dp),
                )
            }
        }
    }
}

@Composable
private fun JobSection(ui: DownloadsUiState, vm: DownloadsViewModel) {
    val job = ui.job
    when {
        job == null || job.state == JobState.DONE -> {
            if (job != null) {
                Text(
                    text = "Pronto: ${job.doneChunks} trechos baixados (páginas ${job.fromPage + 1} a ${job.toPage + 1}).",
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium,
                )
            }
            Button(
                onClick = vm::start,
                enabled = ui.estimate != null && !ui.busy,
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(if (job == null) "Iniciar Download de Áudio" else "Baixar de Novo / Outro Trecho")
            }
        }
        job.state == JobState.RUNNING || job.state == JobState.QUEUED -> {
            val label = if (job.state == JobState.QUEUED) "Na fila de espera..." else "Baixando trechos"
            Text("$label: ${job.doneChunks} de ${job.totalChunks}", style = MaterialTheme.typography.bodyMedium)
            LinearProgressIndicator(
                progress = { if (job.totalChunks > 0) job.doneChunks / job.totalChunks.toFloat() else 0f },
                modifier = Modifier.fillMaxWidth().height(6.dp),
            )
            job.lastError?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error) }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                Button(onClick = vm::pause, shape = RoundedCornerShape(12.dp)) { Text("Pausar") }
                OutlinedButton(onClick = vm::cancel, shape = RoundedCornerShape(12.dp)) { Text("Cancelar") }
            }
        }
        job.state == JobState.PAUSED -> {
            Text("Download Pausado: ${job.doneChunks} de ${job.totalChunks} trechos", style = MaterialTheme.typography.bodyMedium)
            LinearProgressIndicator(
                progress = { if (job.totalChunks > 0) job.doneChunks / job.totalChunks.toFloat() else 0f },
                modifier = Modifier.fillMaxWidth().height(6.dp),
            )
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button(onClick = vm::resume, shape = RoundedCornerShape(12.dp)) { Text("Retomar") }
                OutlinedButton(onClick = vm::cancel, shape = RoundedCornerShape(12.dp)) { Text("Cancelar") }
            }
        }
        else -> { // FAILED
            Text("Falha no download: ${job.doneChunks} de ${job.totalChunks} baixados.", style = MaterialTheme.typography.bodyMedium)
            job.lastError?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error) }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button(onClick = vm::retryFailed, shape = RoundedCornerShape(12.dp)) { Text("Tentar de Novo") }
                OutlinedButton(onClick = vm::cancel, shape = RoundedCornerShape(12.dp)) { Text("Cancelar") }
            }
        }
    }
}

@Composable
private fun ChoiceRow(selected: Boolean, onClick: () -> Unit, label: String) {
    Row(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected = selected, onClick = null)
        Text(
            text = label,
            style = MaterialTheme.typography.bodyLarge,
            modifier = Modifier.padding(start = 12.dp),
        )
    }
}

@Composable
private fun SwitchRow(
    label: String,
    icon: ImageVector,
    checked: Boolean,
    onChange: (Boolean) -> Unit,
) {
    Row(
        Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(20.dp))
        Spacer(Modifier.width(10.dp))
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        Switch(checked = checked, onCheckedChange = onChange)
    }
}
