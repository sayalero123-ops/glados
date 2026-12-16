package es.saya.portal

import android.graphics.Paint
import android.graphics.RuntimeShader
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas

val Azul = Color(0xFF27A7FF)
val Naranja = Color(0xFFFF9A1F)

/** Elipse de energía: hueco oscuro que gira, borde al rojo vivo y lenguas hacia fuera. */
private const val SOMBREADO = """
uniform float2 centro;
uniform float2 radios;
uniform float t;
uniform float abre;
uniform float3 color;

float azar(float2 p) {
    p = fract(p * float2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float ruido(float2 p) {
    float2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(azar(i), azar(i + float2(1, 0)), f.x),
               mix(azar(i + float2(0, 1)), azar(i + float2(1, 1)), f.x), f.y);
}
float nube(float2 p) {
    return ruido(p) * .55 + ruido(p * 2.1 + 7.3) * .3 + ruido(p * 4.3 + 3.1) * .15;
}
half4 main(float2 xy) {
    float2 p = (xy - centro) / (radios * max(abre, .001));
    float r = length(p);
    float2 d = p / max(r, .0001);
    float a = t * .9;
    float2 g = float2(d.x * cos(a) - d.y * sin(a), d.x * sin(a) + d.y * cos(a));
    float lento = nube(g * 1.7 + float2(t * .35, 4.0));
    float rapido = nube(g * 4.0 + float2(9.0, -t * 1.1));
    float x = r - (.93 + .13 * (lento - .5) + .05 * (rapido - .5));

    float dentro = smoothstep(.015, -.03, x);
    float2 q = p * (1.2 + .5 * r);
    float b = t * .5 + (1.0 - r) * 2.2;
    q = float2(q.x * cos(b) - q.y * sin(b), q.x * sin(b) + q.y * cos(b));
    float fondo = nube(q * 2.4 + 20.0);
    float3 hueco = color * (.05 + .34 * fondo * fondo + .30 * smoothstep(-.45, 0.0, x));

    float ancho = .022 + .05 * lento * lento;
    float anillo = exp(-x * x / (ancho * ancho));
    float lengua = pow(rapido, 2.0) * 1.5 * exp(-max(x, 0.0) * 9.0) * step(0.0, x);
    float brillo = .42 * exp(-max(x, 0.0) * 5.5) * step(0.0, x);
    float luz = clamp(anillo + lengua * .8 + brillo * .6, 0.0, 1.0);

    float3 borde = mix(color, float3(1.0, .97, .88), .75 * anillo * anillo);
    float limite = smoothstep(1.75, 1.2, r);
    float alfa = max(dentro * .97, luz * limite) * smoothstep(0.0, .12, abre);
    float3 c = mix(hueco * dentro, borde, luz);
    return half4(half3(c) * alfa, alfa);
}"""

class Pincel(color: Color) {
    private val sombra = RuntimeShader(SOMBREADO).apply { setFloatUniform("color", color.red, color.green, color.blue) }
    private val pintura = Paint()

    fun pintar(d: DrawScope, centro: Offset, radios: Size, t: Float, abre: Float) {
        if (abre <= 0.01f) return
        sombra.setFloatUniform("centro", centro.x, centro.y)
        sombra.setFloatUniform("radios", radios.width, radios.height)
        sombra.setFloatUniform("t", t)
        sombra.setFloatUniform("abre", abre)
        pintura.shader = sombra
        d.drawIntoCanvas {
            it.nativeCanvas.drawRect(
                centro.x - radios.width * 1.8f, centro.y - radios.height * 1.8f,
                centro.x + radios.width * 1.8f, centro.y + radios.height * 1.8f, pintura,
            )
        }
    }
}

/** Segundos desde que se mostró, al ritmo de la pantalla. */
@Composable
fun reloj(): androidx.compose.runtime.State<Float> {
    val t = remember { mutableFloatStateOf(0f) }
    androidx.compose.runtime.LaunchedEffect(Unit) {
        val inicio = withFrameNanos { it }
        while (true) withFrameNanos { t.floatValue = (it - inicio) / 1e9f }
    }
    return t
}

/** Portal decorativo, siempre abierto, que ocupa su hueco. */
@Composable
fun Modifier.portal(color: Color): Modifier {
    val pincel = remember(color) { Pincel(color) }
    val t by reloj()
    return drawBehind {
        pincel.pintar(this, center, Size(size.width * .31f, size.height * .31f), t, 1f)
    }
}
