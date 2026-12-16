package es.saya.portal

import android.app.Application
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

class App : Application() {
    override fun onCreate() {
        super.onCreate()
        Almacen.abrir(this)
        Avisos.canales(this)
    }
}

/** Al encender el móvil o actualizar la app, vuelve a escuchar. */
class Arranque : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        if (i.action == Intent.ACTION_BOOT_COMPLETED || i.action == Intent.ACTION_MY_PACKAGE_REPLACED) Escucha.arrancar(c)
    }
}

/** Notificación apartada sin abrirla: lo guardado sigue en el historial, pero ya no cae. */
class Descartado : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) = Almacen.vistas()
}
