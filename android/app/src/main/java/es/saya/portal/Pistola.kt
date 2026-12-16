package es.saya.portal

import android.graphics.BitmapFactory
import android.os.VibrationEffect
import android.os.Vibrator
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** La pistola: al tocarla dispara al techo, se abre el portal azul y [alAbrir]. */
@Composable
fun Galeria(modifier: Modifier, alAbrir: () -> Unit) {
    val c = LocalContext.current
    // La imagen sale del Portal 2 de cada uno (render/hacer.sh) y no se reparte: sin ella, un botón.
    val imagen = remember {
        runCatching { c.assets.open("pistola.webp").use { BitmapFactory.decodeStream(it).asImageBitmap() } }.getOrNull()
    }
    val alcance = rememberCoroutineScope()
    val bala = remember { Animatable(0f) }
    val abre = remember { Animatable(0f) }
    val golpe = remember { Animatable(0f) }
    val pincel = remember { Pincel(Azul) }
    val t by reloj()

    fun disparar() {
        if (bala.isRunning || abre.value > 0f) return
        alcance.launch {
            c.getSystemService(Vibrator::class.java)?.vibrate(VibrationEffect.createPredefined(VibrationEffect.EFFECT_HEAVY_CLICK))
            launch { golpe.animateTo(1f, tween(50)); golpe.animateTo(0f, spring(.45f, Spring.StiffnessLow)) }
            bala.animateTo(1f, tween(170, easing = LinearEasing))
            bala.snapTo(0f)
            abre.animateTo(1f, spring(.5f, Spring.StiffnessMediumLow))
            delay(250)
            alAbrir()
            delay(1200)
            abre.animateTo(0f, tween(300))
        }
    }
    BoxWithConstraints(
        modifier.drawBehind {
            val centro = Offset(size.width / 2, size.height * .27f)
            pincel.pintar(this, centro, Size(size.width * .33f, size.width * .105f), t, abre.value)
            if (bala.value > 0f) for (i in 0..7) {
                val k = (bala.value - i * .05f).coerceAtLeast(0f)
                val p = Offset(centro.x, size.height * .52f + (centro.y - size.height * .52f) * k)
                val r = (22 - i * 2).dp.toPx()
                drawCircle(Brush.radialGradient(listOf(Color.White, Azul, Color.Transparent), p, r), r, p, alpha = 1f - i * .11f)
            }
        }
    ) {
        val toque = Modifier.align(Alignment.BottomCenter).padding(bottom = 12.dp)
        if (imagen == null) Button(
            onClick = ::disparar, modifier = toque,
            colors = ButtonDefaults.buttonColors(containerColor = Azul, contentColor = Color(0xFF00172A)),
        ) { Text("Abrir el portal", fontSize = 16.sp) }
        else Image(
            imagen, "Abrir el portal al PC",
            toque.size(190.dp)
                .clickable(remember { MutableInteractionSource() }, null, onClick = ::disparar)
                .graphicsLayer {
                    translationY = golpe.value * 26.dp.toPx()
                    rotationZ = 8f - golpe.value * 7f
                    transformOrigin = androidx.compose.ui.graphics.TransformOrigin(.5f, .9f)
                },
        )
    }
}
