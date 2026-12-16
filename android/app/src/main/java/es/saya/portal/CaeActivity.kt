package es.saya.portal

import android.content.Intent
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import kotlin.math.abs

/** Se abre al tocar la notificación, sobre lo que haya en pantalla: portal arriba y todo cae. */
class CaeActivity : ComponentActivity() {
    private var tanda by mutableStateOf<List<Cosa>>(emptyList())
    private var vez by mutableIntStateOf(0)

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        enableEdgeToEdge()
        recoger(intent)
        setContent { androidx.compose.runtime.key(vez) { Caida(tanda, ::finish) } }
    }

    override fun onNewIntent(i: Intent) {
        super.onNewIntent(i)
        recoger(i)
    }

    /** Lo pendiente o, desde el historial, una cosa concreta. */
    private fun recoger(i: Intent) {
        val id = i.getStringExtra("id")
        val todas = Almacen.cosas.value.filter { it.entra }
        val toca = if (id != null) todas.filter { it.id == id } else todas.filter { !it.lista }.reversed()
        if (toca.isEmpty() && tanda.isEmpty()) return finish()
        if (toca.isNotEmpty()) { tanda = toca; vez++ }
        if (id == null) {
            Almacen.vistas()
            Avisos.quitar(this)
        }
    }
}

/** Un cuerpo con su gravedad. Las posiciones son del centro. */
private class Cuerpo(val metaX: Float, val suelo: Float, val sale: Float) {
    var x by mutableStateOf(0f)
    var y by mutableStateOf(-1e5f)
    var giro by mutableStateOf(0f)
    var quieto by mutableStateOf(false)
    var vy = 0f
    var vGiro = 0f
    var reposo = 0f
}

private const val MAXIMO = 12

@Composable
private fun Caida(todas: List<Cosa>, cerrar: () -> Unit) {
    val c = LocalContext.current
    val cosas = remember { todas.takeLast(MAXIMO) }
    val velo = remember { Animatable(0f) }
    val abre = remember { Animatable(0f) }
    val pincel = remember { Pincel(Naranja) }
    val t by reloj()
    var fotos by remember { mutableStateOf<Map<String, ImageBitmap>?>(null) }
    var caido by remember { mutableStateOf(false) }
    val vibra = remember { c.getSystemService(Vibrator::class.java) }

    BoxWithConstraints(
        Modifier.fillMaxSize().drawBehind { drawRect(Color.Black, alpha = .62f * velo.value) }
            .clickable(remember { MutableInteractionSource() }, null, onClick = cerrar)
    ) {
        val d = LocalDensity.current
        val w = constraints.maxWidth.toFloat()
        val h = constraints.maxHeight.toFloat()
        val centro = Offset(w / 2, h * .155f)
        val radios = Size(w * .36f, w * .115f)

        val columnas = when { cosas.size == 1 -> 1; cosas.size <= 4 -> 2; else -> 3 }
        val lado = when (columnas) { 1 -> w * .6f; 2 -> w * .4f; else -> w * .28f }
        val alto = lado * if (columnas == 1) 1.15f else 1f
        val base = h - with(d) { 190.dp.toPx() }
        val cuerpos = remember(w, h) {
            cosas.mapIndexed { i, _ ->
                val enFila = minOf(columnas, cosas.size - i / columnas * columnas)
                val paso = lado * 1.08f
                Cuerpo(
                    metaX = w / 2 + (i % columnas - (enFila - 1) / 2f) * paso,
                    suelo = base - alto / 2 - (i / columnas) * alto * .82f,
                    sale = i * .28f,
                )
            }
        }

        LaunchedEffect(cuerpos) {
            launch { velo.animateTo(1f, tween(260)) }
            fotos = cosas.mapNotNull { x -> miniatura(c, x)?.let { x.id to it } }.toMap()
            abre.animateTo(1f, spring(dampingRatio = .55f, stiffness = Spring.StiffnessMediumLow))
            val g = h * 3.1f
            var antes = withFrameNanos { it }
            val inicio = antes
            while (cuerpos.any { !it.quieto }) {
                val ahora = withFrameNanos { it }
                val dt = ((ahora - antes) / 1e9f).coerceAtMost(.033f)
                antes = ahora
                val pasado = (ahora - inicio) / 1e9f
                cuerpos.forEachIndexed { i, b ->
                    if (b.quieto || pasado < b.sale) return@forEachIndexed
                    if (b.y < -1e4f) { // asoma por el hueco
                        b.x = centro.x
                        b.y = centro.y - alto * .62f
                        b.giro = if (i % 2 == 0) -9f else 11f
                        b.vGiro = if (i % 2 == 0) 26f else -30f
                    }
                    b.vy += g * dt
                    b.y += b.vy * dt
                    b.giro += b.vGiro * dt
                    if (b.y > centro.y + alto * .5f) b.x += (b.metaX - b.x) * (1 - Math.exp(-7.0 * dt).toFloat())
                    if (b.y >= b.suelo) {
                        b.y = b.suelo
                        val choque = b.vy
                        if (choque > h * .12f) {
                            b.vy = -choque * .36f
                            b.vGiro = -b.giro * 5f
                            vibra?.vibrate(
                                VibrationEffect.createPredefined(
                                    if (choque > h * .9f) VibrationEffect.EFFECT_HEAVY_CLICK else VibrationEffect.EFFECT_TICK
                                )
                            )
                        } else {
                            b.vy = 0f
                            b.vGiro = 0f
                            val meta = if (cosas.size == 1) 0f else ((i * 37) % 9 - 4).toFloat()
                            b.giro += (meta - b.giro) * .25f
                            b.reposo += dt
                            if (b.reposo > .45f && abs(b.x - b.metaX) < 1f) { b.giro = meta; b.quieto = true }
                        }
                    }
                }
            }
            caido = true
            abre.animateTo(0f, tween(320))
        }

        Box(Modifier.fillMaxSize().drawBehind { pincel.pintar(this, centro, radios, t, abre.value) })
        // Lo que aún no ha pasado por el hueco no se ve.
        Box(
            Modifier.fillMaxSize().drawWithContent {
                val hueco = Path().apply {
                    val r = Size(radios.width * .95f * abre.value, radios.height * .95f * abre.value)
                    if (!caido) addOval(Rect(centro.x - r.width, centro.y - r.height, centro.x + r.width, centro.y + r.height))
                    addRect(Rect(0f, if (caido) 0f else centro.y, size.width, size.height))
                }
                clipPath(hueco) { this@drawWithContent.drawContent() }
            }
        ) {
            val f = fotos
            if (f != null) cosas.forEachIndexed { i, x ->
                val b = cuerpos[i]
                Ficha(
                    x, f[x.id],
                    Modifier.graphicsLayer {
                        translationX = b.x - lado / 2
                        translationY = b.y - alto / 2
                        rotationZ = b.giro
                        val k = if (b.y < -1e4f) 0f else 1f
                        alpha = k
                    }.size(with(d) { lado.toDp() }, with(d) { alto.toDp() })
                        .clickable { abrir(c, x); if (x.clase != "texto" && cosas.size == 1) cerrar() },
                )
            }
        }

        AnimatedVisibility(
            caido, Modifier.align(Alignment.BottomCenter),
            enter = fadeIn() + slideInVertically { it / 3 },
        ) {
            Column(
                Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 24.dp, vertical = 16.dp),
                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                val x = cosas.last()
                Text(
                    x.frase.ifEmpty { if (cosas.size == 1) x.nombre else "${cosas.size} cosas" },
                    color = Tinta, fontSize = 16.sp, lineHeight = 21.sp, maxLines = 3, overflow = TextOverflow.Ellipsis,
                    textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (cosas.size == 1) Button(
                        onClick = { abrir(c, x); cerrar() },
                        colors = ButtonDefaults.buttonColors(containerColor = Naranja, contentColor = Color(0xFF2A1600)),
                    ) { Text(if (x.clase == "texto") "Copiar" else "Abrir", fontWeight = FontWeight.Bold) }
                    OutlinedButton(onClick = { compartir(c, cosas) }) { Text("Compartir", color = Tinta) }
                }
            }
        }
    }
}
