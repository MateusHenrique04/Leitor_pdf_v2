package com.lector.app.ui.reader

import android.Manifest
import android.app.Application
import android.content.pm.PackageManager
import android.os.Build
import android.os.SystemClock
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.AccessTime
import androidx.compose.material.icons.filled.FastForward
import androidx.compose.material.icons.filled.FastRewind
import androidx.compose.material.icons.filled.FormatListBulleted
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Translate
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.lector.app.data.LectorPrefs
import com.lector.app.data.ThemeMode
import com.lector.app.domain.FitMode
import com.lector.app.domain.NarrationState
import com.lector.app.domain.NarrationStatus
import com.lector.app.domain.PageNavigator
import com.lector.app.domain.RenderPolicy
import com.lector.app.ui.downloads.AudioSheet
import com.lector.app.ui.theme.label
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch
import kotlin.math.max
import kotlin.math.roundToInt

private const val BARS_HIDE_MS = 4_000L

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReaderScreen(bookId: String, onBack: () -> Unit) {
    val app = LocalContext.current.applicationContext as Application
    val vm: ReaderViewModel = viewModel(key = bookId, factory = ReaderViewModel.Factory(app, bookId))
    val uiState by vm.state.collectAsStateWithLifecycle()
    val rendered by vm.rendered.collectAsStateWithLifecycle()
    val probe by vm.probeReport.collectAsStateWithLifecycle()
    val narration by vm.narration.collectAsStateWithLifecycle()
    val highlight by vm.highlight.collectAsStateWithLifecycle()
    val highlightMode by vm.highlightMode.collectAsStateWithLifecycle()
    val highlightColor by vm.highlightColor.collectAsStateWithLifecycle()
    val syncPrompt by vm.syncPrompt.collectAsStateWithLifecycle()

    val context = LocalContext.current
    var askedNotifications by rememberSaveable { mutableStateOf(false) }
    val notificationLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        vm.toggleNarration()
    }
    val onToggleNarration = {
        val needs = Build.VERSION.SDK_INT >= 33 && !askedNotifications &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        if (needs) {
            askedNotifications = true
            notificationLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            vm.toggleNarration()
        }
    }
    val indexState by vm.indexState.collectAsStateWithLifecycle()
    val translationState by vm.translationState.collectAsStateWithLifecycle()
    val toc by vm.toc.collectAsStateWithLifecycle()
    val pageState = rememberSaveable(saver = PageViewState.Saver) { PageViewState() }

    val shown = (uiState as? ReaderUiState.Ready)?.page
    LaunchedEffect(highlight?.page, highlight?.word, shown) {
        val h = highlight ?: return@LaunchedEffect
        val w = h.word ?: return@LaunchedEffect
        if (h.page == shown) pageState.ensureVisible(w)
    }
    var showJump by remember { mutableStateOf(false) }
    var showAudio by remember { mutableStateOf(false) }
    var showToc by remember { mutableStateOf(false) }
    var showSleepTimer by remember { mutableStateOf(false) }
    var menuOpen by remember { mutableStateOf(false) }
    var themeMenuOpen by remember { mutableStateOf(false) }
    val ready = uiState as? ReaderUiState.Ready

    var barsVisible by rememberSaveable { mutableStateOf(true) }
    val lastTouch = remember { LongArray(1) { SystemClock.uptimeMillis() } }
    val showBars = barsVisible || ready == null
    val isTranslating = translationState !is com.lector.app.domain.TranslationUiState.Idle
    val autoHide = ready != null && barsVisible && !menuOpen && !themeMenuOpen && !showJump && !showAudio && probe == null && !isTranslating
    LaunchedEffect(autoHide) {
        if (!autoHide) return@LaunchedEffect
        lastTouch[0] = SystemClock.uptimeMillis()
        while (true) {
            val wait = BARS_HIDE_MS - (SystemClock.uptimeMillis() - lastTouch[0])
            if (wait <= 0) {
                barsVisible = false
                break
            }
            delay(wait)
        }
    }
    val toggleBars = { barsVisible = !showBars }

    val themePrefs = remember { LectorPrefs(app) }
    val themeMode by themePrefs.themeMode.collectAsStateWithLifecycle(initialValue = ThemeMode.SYSTEM)
    val scope = rememberCoroutineScope()

    LaunchedEffect(ready?.page, ready?.pageSize) {
        ready?.let { pageState.onPageChanged(it.pageSize) }
    }

    LaunchedEffect(ready?.page, rendered?.page, rendered?.pixelsPerPoint) {
        val r = ready ?: return@LaunchedEffect
        snapshotFlow { pageState.scale to pageState.viewport }.collectLatest { (scale, _) ->
            if (scale <= 0f) return@collectLatest
            delay(80)
            val needed = RenderPolicy.neededScale(
                scale, RenderPolicy.MAX_RENDER_PIXELS, r.pageSize.width, r.pageSize.height,
            )
            val current = rendered?.takeIf { it.page == r.page }?.pixelsPerPoint ?: 0f
            if (!RenderPolicy.isAcceptable(current, needed)) vm.requestRender(r.page, needed)
        }
    }

    Scaffold { padding ->
        Box(Modifier.padding(padding).fillMaxSize()) {
            when (val s = uiState) {
                ReaderUiState.Loading ->
                    CircularProgressIndicator(Modifier.align(Alignment.Center))
                is ReaderUiState.Error ->
                    Column(
                        Modifier.align(Alignment.Center).padding(32.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(16.dp),
                    ) {
                        Text(s.message, style = MaterialTheme.typography.bodyLarge)
                        Button(onClick = onBack) { Text("Voltar") }
                    }
                is ReaderUiState.Ready ->
                    PageCanvas(
                        page = s.page,
                        state = pageState,
                        rendered = rendered,
                        highlight = highlight,
                        highlightMode = highlightMode,
                        highlightColor = highlightColor,
                        onSwipePage = { dir -> if (dir > 0) vm.next() else vm.prev() },
                        onTap = toggleBars,
                        onLongPress = { screenOffset ->
                            val pdfPoint = pageState.screenToPdfPoint(screenOffset)
                            if (pdfPoint != null) {
                                vm.translateWordAt(s.page, pdfPoint.x, pdfPoint.y)
                            }
                        },
                    )
            }

            // Topo: Barra translúcida com título, menu de opções e tema
            Column(Modifier.align(Alignment.TopCenter)) {
                AnimatedVisibility(visible = showBars, enter = fadeIn(), exit = fadeOut()) {
                    TopAppBar(
                        modifier = Modifier.observeTouches { lastTouch[0] = SystemClock.uptimeMillis() },
                        windowInsets = WindowInsets(0.dp, 0.dp, 0.dp, 0.dp),
                        colors = TopAppBarDefaults.topAppBarColors(
                            containerColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.92f),
                        ),
                        title = { Text(ready?.title ?: "Lector", maxLines = 1, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold) },
                        navigationIcon = {
                            IconButton(onClick = onBack) {
                                Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Voltar à biblioteca")
                            }
                        },
                        actions = {
                            if (ready != null) {
                                IconButton(onClick = { showToc = true }) {
                                    Icon(Icons.AutoMirrored.Filled.List, contentDescription = "Sumário / Capítulos")
                                }
                                IconButton(onClick = { showAudio = true }) {
                                    Icon(Icons.AutoMirrored.Filled.VolumeUp, contentDescription = "Configurar áudio")
                                }
                                IconButton(onClick = { vm.openTranslationDialog() }) {
                                    Icon(Icons.Default.Translate, contentDescription = "Traduzir texto")
                                }
                                Box {
                                    IconButton(onClick = { menuOpen = true }) {
                                        Icon(Icons.Default.MoreVert, contentDescription = "Mais opções")
                                    }
                                    DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                                        DropdownMenuItem(
                                            text = { Text("Sumário de Capítulos") },
                                            onClick = { menuOpen = false; showToc = true },
                                        )
                                        DropdownMenuItem(
                                            text = { Text(if (pageState.fitMode == FitMode.WIDTH) "Ajustar à página inteira" else "Ajustar à largura") },
                                            onClick = {
                                                menuOpen = false
                                                pageState.changeFitMode(if (pageState.fitMode == FitMode.WIDTH) FitMode.PAGE else FitMode.WIDTH)
                                            },
                                        )
                                        DropdownMenuItem(text = { Text("Diminuir zoom") }, onClick = { menuOpen = false; pageState.zoomStep(-1) })
                                        DropdownMenuItem(
                                            text = { Text("Zoom ${(pageState.zoom * 100).roundToInt()}% (restaurar)") },
                                            onClick = { menuOpen = false; pageState.resetView() },
                                        )
                                        DropdownMenuItem(text = { Text("Aumentar zoom") }, onClick = { menuOpen = false; pageState.zoomStep(+1) })
                                        DropdownMenuItem(
                                            text = { Text("Tema de leitura: ${themeMode.label()}") },
                                            onClick = { menuOpen = false; themeMenuOpen = true },
                                        )
                                    }
                                    DropdownMenu(expanded = themeMenuOpen, onDismissRequest = { themeMenuOpen = false }) {
                                        ThemeMode.entries.forEach { mode ->
                                            DropdownMenuItem(
                                                text = { Text((if (mode == themeMode) "✓  " else "     ") + mode.label()) },
                                                onClick = {
                                                    themeMenuOpen = false
                                                    scope.launch { themePrefs.setThemeMode(mode) }
                                                },
                                            )
                                        }
                                    }
                                }
                            }
                        },
                    )
                }
                IndexBanner(indexState, onRetry = vm::retryIndex)
            }

            // Base: Mini-Player Flutuante de Áudio & Navegador de Páginas
            ready?.let { r ->
                AnimatedVisibility(
                    visible = showBars,
                    modifier = Modifier.align(Alignment.BottomCenter),
                    enter = fadeIn(),
                    exit = fadeOut(),
                ) {
                    Box(
                        Modifier
                            .padding(horizontal = 16.dp, vertical = 16.dp)
                            .observeTouches { lastTouch[0] = SystemClock.uptimeMillis() },
                    ) {
                        FloatingAudioPillPlayer(
                            indexInfo = indexInfo(indexState, r.page, narration, vm.isMine(narration)),
                            narrationEnabled = indexState is IndexState.Ready,
                            narration = narration,
                            narrationMine = vm.isMine(narration),
                            onToggleNarration = onToggleNarration,
                            onSentencePrev = vm::previousSentence,
                            onSentenceNext = vm::nextSentence,
                            onSpeed = vm::setNarrationSpeed,
                            onOpenSleepTimer = { showSleepTimer = true },
                            page = r.page,
                            total = r.totalPages,
                            onPrev = vm::prev,
                            onNext = vm::next,
                            onSeek = vm::goTo,
                            onLabelClick = { showJump = true },
                            onOpenAudioSheet = { showAudio = true },
                        )
                    }
                }
            }
        }
    }

    if (showToc && ready != null) {
        TocDialog(
            toc = toc,
            currentPage = ready.page,
            onDismiss = { showToc = false },
            onSelectPage = { pageIdx -> vm.goTo(pageIdx) },
        )
    }

    if (showSleepTimer) {
        SleepTimerDialog(
            currentTimerMinutes = narration.sleepTimerMinutes,
            onDismiss = { showSleepTimer = false },
            onSelectMinutes = { min -> vm.setSleepTimer(min) },
        )
    }

    if (showAudio) {
        AudioSheet(bookId = bookId, onDismiss = { showAudio = false }, onTextDiagnostic = vm::runTextProbe)
    }
    if (showJump && ready != null) {
        JumpToPageDialog(
            total = ready.totalPages,
            onDismiss = { showJump = false },
            onConfirm = { index -> vm.goTo(index); showJump = false },
        )
    }

    syncPrompt?.let { p ->
        AlertDialog(
            onDismissRequest = vm::declineRemote,
            title = { Text("Sincronização") },
            text = { Text("No outro aparelho você parou na página ${p.page + 1}. Ir para lá?") },
            confirmButton = { TextButton(onClick = vm::acceptRemote) { Text("Ir para lá") } },
            dismissButton = { TextButton(onClick = vm::declineRemote) { Text("Ficar aqui") } },
        )
    }

    probe?.let { report ->
        AlertDialog(
            onDismissRequest = vm::dismissProbe,
            title = { Text("Medição do texto (temporário)") },
            text = {
                SelectionContainer {
                    Text(
                        report,
                        fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.verticalScroll(rememberScrollState()),
                    )
                }
            },
            confirmButton = { TextButton(onClick = vm::dismissProbe) { Text("Fechar") } },
        )
    }

    TranslationSheet(
        state = translationState,
        onDismiss = vm::dismissTranslation,
        onTranslate = vm::translateText,
    )
}

/** Mini-Player Flutuante estilo Speechify/Spotify em formato de Pílula. */
@Composable
private fun FloatingAudioPillPlayer(
    indexInfo: String,
    narrationEnabled: Boolean,
    narration: NarrationState,
    narrationMine: Boolean,
    onToggleNarration: () -> Unit,
    onSentencePrev: () -> Unit,
    onSentenceNext: () -> Unit,
    onSpeed: (Float) -> Unit,
    onOpenSleepTimer: () -> Unit,
    page: Int,
    total: Int,
    onPrev: () -> Unit,
    onNext: () -> Unit,
    onSeek: (Int) -> Unit,
    onLabelClick: () -> Unit,
    onOpenAudioSheet: () -> Unit,
) {
    var sliderValue by remember(page) { mutableFloatStateOf(page.toFloat()) }
    val speeds = listOf(0.75f, 1f, 1.25f, 1.5f, 2f)
    val active = narrationMine && (narration.status == NarrationStatus.PLAYING || narration.status == NarrationStatus.LOADING)

    Surface(
        shape = RoundedCornerShape(28.dp),
        tonalElevation = 6.dp,
        shadowElevation = 8.dp,
        color = MaterialTheme.colorScheme.surfaceContainerHigh.copy(alpha = 0.95f),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
        ) {
            // Linha do Índice / Informações da narração
            Text(
                text = indexInfo,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                minLines = 1,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.align(Alignment.CenterHorizontally),
            )

            Spacer(Modifier.height(4.dp))

            // Controles de Player TTS em Pílula
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                // Botão de Velocidade
                Surface(
                    onClick = {
                        val i = speeds.indexOfFirst { it == narration.speed }
                        onSpeed(speeds[(i + 1) % speeds.size])
                    },
                    shape = RoundedCornerShape(16.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                ) {
                    Text(
                        text = "${narration.speed.toString().replace('.', ',')}x",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                    )
                }

                // Sleep Timer Button / Badge
                IconButton(onClick = onOpenSleepTimer) {
                    val remainingMs = narration.sleepTimerRemainingMs
                    if (remainingMs != null) {
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = MaterialTheme.colorScheme.primaryContainer,
                        ) {
                            Text(
                                text = "⏱ " + formatRemainingTime(remainingMs),
                                style = MaterialTheme.typography.labelSmall,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onPrimaryContainer,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 4.dp),
                            )
                        }
                    } else {
                        Icon(
                            imageVector = Icons.Default.AccessTime,
                            contentDescription = "Timer para dormir",
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }

                // Frase Anterior
                IconButton(
                    onClick = onSentencePrev,
                    enabled = narrationEnabled && narrationMine,
                ) {
                    Icon(
                        imageVector = Icons.Default.FastRewind,
                        contentDescription = "Frase anterior",
                    )
                }

                // Botão Principal Play/Pause Circular
                Surface(
                    onClick = onToggleNarration,
                    enabled = narrationEnabled,
                    shape = CircleShape,
                    color = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.primaryContainer,
                    modifier = Modifier.size(52.dp),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        if (narration.status == NarrationStatus.LOADING) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(24.dp),
                                color = MaterialTheme.colorScheme.onPrimaryContainer,
                                strokeWidth = 2.5.dp,
                            )
                        } else {
                            Icon(
                                imageVector = if (active) Icons.Default.Pause else Icons.Default.PlayArrow,
                                contentDescription = if (active) "Pausar" else "Ouvir",
                                tint = if (active) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onPrimaryContainer,
                                modifier = Modifier.size(30.dp),
                            )
                        }
                    }
                }

                // Próxima Frase
                IconButton(
                    onClick = onSentenceNext,
                    enabled = narrationEnabled && narrationMine,
                ) {
                    Icon(
                        imageVector = Icons.Default.FastForward,
                        contentDescription = "Próxima frase",
                    )
                }

                // Opções de Voz / Áudio
                IconButton(onClick = onOpenAudioSheet) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.VolumeUp,
                        contentDescription = "Configurar áudio",
                        tint = MaterialTheme.colorScheme.primary,
                    )
                }
            }

            Spacer(Modifier.height(4.dp))

            // Barra de Progresso e Navegação por Páginas
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.fillMaxWidth(),
            ) {
                IconButton(onClick = onPrev, enabled = page > 0, modifier = Modifier.size(36.dp)) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Página anterior", modifier = Modifier.size(20.dp))
                }
                Slider(
                    value = sliderValue,
                    onValueChange = { sliderValue = it },
                    onValueChangeFinished = { onSeek(sliderValue.roundToInt()) },
                    valueRange = 0f..max(1, total - 1).toFloat(),
                    enabled = total > 1,
                    modifier = Modifier.weight(1f),
                )
                IconButton(onClick = onNext, enabled = page < total - 1, modifier = Modifier.size(36.dp)) {
                    Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = "Próxima página", modifier = Modifier.size(20.dp))
                }
            }

            // Rótulo da Página Atual
            Text(
                text = "${sliderValue.roundToInt() + 1} de $total",
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.Bold,
                modifier = Modifier
                    .align(Alignment.CenterHorizontally)
                    .clip(RoundedCornerShape(8.dp))
                    .clickable(onClick = onLabelClick)
                    .padding(horizontal = 8.dp, vertical = 2.dp),
            )
        }
    }
}

@Composable
private fun TocDialog(
    toc: List<com.lector.app.domain.TocItem>,
    currentPage: Int,
    onDismiss: () -> Unit,
    onSelectPage: (Int) -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Sumário / Capítulos", fontWeight = FontWeight.Bold) },
        text = {
            if (toc.isEmpty()) {
                Text("Nenhum sumário ou capítulo encontrado neste livro.")
            } else {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(320.dp)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    toc.forEach { item ->
                        val isSelected = item.pageIndex == currentPage
                        Surface(
                            onClick = { onSelectPage(item.pageIndex); onDismiss() },
                            shape = RoundedCornerShape(10.dp),
                            color = if (isSelected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(horizontal = 14.dp, vertical = 10.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = item.title,
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f),
                                )
                                Spacer(Modifier.width(8.dp))
                                Text(
                                    text = "pág. ${item.pageIndex + 1}",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("Fechar") } },
    )
}

@Composable
private fun SleepTimerDialog(
    currentTimerMinutes: Int,
    onDismiss: () -> Unit,
    onSelectMinutes: (Int) -> Unit,
) {
    val options = listOf(
        0 to "Desligado",
        15 to "15 minutos",
        30 to "30 minutos",
        45 to "45 minutos",
        60 to "60 minutos",
    )
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Timer para Dormir", fontWeight = FontWeight.Bold) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                options.forEach { (min, label) ->
                    Surface(
                        onClick = { onSelectMinutes(min); onDismiss() },
                        shape = RoundedCornerShape(12.dp),
                        color = if (currentTimerMinutes == min) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(
                            text = label,
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = if (currentTimerMinutes == min) FontWeight.Bold else FontWeight.Normal,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
                        )
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("Cancelar") } },
    )
}

private fun formatRemainingTime(ms: Long): String {
    val totalSec = (ms / 1000L).coerceAtLeast(0)
    val min = totalSec / 60
    val sec = totalSec % 60
    return String.format(java.util.Locale.US, "%02d:%02d", min, sec)
}

/** Faixa fina no topo: progresso ao preparar o livro (1ª vez) ou erro com "Tentar de novo". */
@Composable
private fun IndexBanner(state: IndexState, onRetry: () -> Unit) {
    when (state) {
        is IndexState.Building -> Surface(tonalElevation = 2.dp) {
            Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
                Text(
                    "Preparando o livro para narração… ${state.donePages}/${state.totalPages} páginas",
                    style = MaterialTheme.typography.labelMedium,
                )
                LinearProgressIndicator(
                    progress = { if (state.totalPages > 0) state.donePages / state.totalPages.toFloat() else 0f },
                    modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
                )
            }
        }
        is IndexState.Failed -> Surface(tonalElevation = 2.dp, color = MaterialTheme.colorScheme.errorContainer) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    "Não consegui preparar o livro: ${state.message}",
                    style = MaterialTheme.typography.labelMedium,
                    modifier = Modifier.weight(1f),
                )
                TextButton(onClick = onRetry) { Text("Tentar de novo") }
            }
        }
        else -> Unit
    }
}

private fun indexInfo(state: IndexState, page: Int, narration: NarrationState, mine: Boolean): String {
    if (mine && narration.status != NarrationStatus.IDLE) {
        val chunk = narration.chunk
        val total = (state as? IndexState.Ready)?.index?.chunks?.size ?: 0
        val where = if (chunk != null) "trecho ${chunk.index + 1}/$total • pág. ${chunk.pageIndex + 1}" else ""
        val word = narration.timings.getOrNull(narration.wordIndex)?.word.orEmpty()
        val status = when (narration.status) {
            NarrationStatus.LOADING -> "sintetizando…"
            NarrationStatus.PLAYING -> "falando: $word" + if (narration.fromCache) " • offline" else ""
            NarrationStatus.PAUSED -> "pausado"
            NarrationStatus.ENDED -> "fim do livro"
            NarrationStatus.ERROR -> "erro: ${narration.error.orEmpty()}"
            NarrationStatus.IDLE -> ""
        }
        return "$where • $status"
    }
    return when (state) {
        is IndexState.Ready -> {
            val here = state.index.chunksStartingOn(page).size
            "Narração: ${state.index.chunks.size} trechos | começam nesta página: $here"
        }
        IndexState.NoText -> "Narração: este livro não tem texto (escaneado?)"
        is IndexState.Building -> "Narração: preparando o livro…"
        is IndexState.Failed -> "Narração: indisponível"
        IndexState.Idle -> ""
    }
}

@Composable
private fun JumpToPageDialog(total: Int, onDismiss: () -> Unit, onConfirm: (Int) -> Unit) {
    var text by remember { mutableStateOf("") }
    val parsed = PageNavigator.parseUserPage(text, total)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Ir para a página") },
        text = {
            OutlinedTextField(
                value = text,
                onValueChange = { text = it.filter(Char::isDigit).take(6) },
                label = { Text("Página (1 a $total)") },
                singleLine = true,
                isError = text.isNotEmpty() && parsed == null,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            )
        },
        confirmButton = { TextButton(enabled = parsed != null, onClick = { parsed?.let(onConfirm) }) { Text("Ir") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancelar") } },
    )
}

private fun Modifier.observeTouches(onTouch: () -> Unit): Modifier = pointerInput(Unit) {
    awaitPointerEventScope {
        while (true) {
            awaitPointerEvent(PointerEventPass.Initial)
            onTouch()
        }
    }
}
