# GLaDOS, para tu escritorio

Una asistente para Linux (KDE Plasma) que cuelga de la esquina de la pantalla, contesta con Claude y habla con una voz que corre en tu propio PC. Te ayuda. No finge que le apetezca.

<!-- the cake is a lie - fatrat -->

[![Demostración: GLaDOS, Wheatley y el portal al móvil](docs/vista.webp)](docs/demo.mp4)

**[Ver el vídeo completo, con sonido](docs/demo.mp4)** (1 min 14 s)

## Qué hace

- **Habla contigo.** Escribe, o usa los comandos rápidos que empiezan por `/` (`/ayuda` los enseña todos).
- **Actúa en el PC:** temporizadores, notas, programas, búsquedas, volumen, brillo, capturas… Es una lista cerrada, en [`acciones.py`](acciones.py): Claude no puede ejecutar órdenes de terminal.
- **Wheatley, el becario,** asoma cuando ella habla o piensa demasiado. Púlsalo y la calla a media frase, de un cabezazo.
- **Portal al móvil.** Toca la pistola, suelta un archivo, un enlace o un texto en el portal azul, y cae en tu Android. Al revés, igual.
- **Es tu DJ, a su pesar.** Pídele una canción, aunque sea a medias o mal escrita, una de tus listas o una sesión de una hora. La música calla mientras ella habla. Necesita Metrolist y [musica-escritorio](https://github.com/sayalero123-ops/musica-escritorio), que además le pone una torreta que canta.
- **Cámaras de pruebas.** Dile que vas a estudiar una hora: te vigila, se burla si abres un juego y al acabar te pone nota.

## Qué necesitas

| | |
|---|---|
| **Claude Code** | Con **tu propia sesión y suscripción**. GLaDOS usa el comando `claude` ya iniciado; aquí no hay ninguna clave. Consume de tu plan. |
| **Portal 2** | **Instalado en Steam.** Las imágenes se generan en tu PC a partir de tu copia. En este repo no están. |
| **Linux con KDE Plasma 6 en Wayland** | En otro escritorio puede abrirse como una ventana normal; no está probado. |
| **Para el portal al móvil** | Android 13 o posterior, `adb`, y Tailscale si lo quieres sin cable. Es opcional. |

En Arch y derivadas:

```bash
sudo pacman -S --needed pyside6 layer-shell-qt qt6-tools ffmpeg uv curl pipewire-audio android-tools
```

## Instalar

```bash
git clone https://github.com/sayalero123-ops/glados.git
cd glados
./instalar.sh
```

No usa sudo. Descarga la voz (unos 60 MB) y, de forma temporal, Blender (unos 400 MB) para renderizar a GLaDOS, a Wheatley y la pistola. Ese paso tarda, sobre todo sin tarjeta NVIDIA.

Si Portal 2 está en un sitio poco habitual: `PORTAL2="/ruta/a/Portal 2" ./instalar.sh`

Después búscala en el menú como **GLaDOS**, ejecuta `glados`, o añade su widget (una porción de tarta) a un panel. No borres la carpeta: el programa se ejecuta desde ahí.

## El portal al móvil

La app está en [`android/`](android). Se compila en tu PC, después de `./instalar.sh`, porque la pistola que lleva dentro también sale de tu Portal 2. Hace falta el SDK de Android (viene con Android Studio) y un JDK 17 o posterior.

1. Activa la depuración USB en el móvil y conéctalo por cable.
2. Compílala e instálala:
   ```bash
   cd android
   echo "sdk.dir=$HOME/Android/Sdk" > local.properties
   ./gradlew assembleDebug
   adb install app/build/outputs/apk/debug/app-debug.apk
   ```
3. Une los dos lados: `glados --emparejar`
4. Abre **Portal** en el móvil y acepta los permisos que pide. El de las fotos solo sirve para «pásame la última foto».

Desde el PC: toca la pistola o arrastra algo hasta GLaDOS. Desde el móvil: toca la pistola en la app, o usa Compartir → Portal en cualquier otra. Lo recibido queda en `Descargas/Portal`, en los dos.

Sin cable funciona por Tailscale, encendido en ambos. El móvil solo atiende a Tailscale y al cable, y con la clave que se crea al emparejar.

## Privacidad

- A Claude le llega lo que escribes, los últimos 15 turnos de conversación, tus notas y temporizadores, los resultados de tus cámaras de pruebas, la lista de programas instalados y datos básicos del PC (hora, batería, carga, disco).
- También lo que está sonando en cualquier reproductor. Si usas Metrolist con `musica`, además los nombres de tus listas, tus artistas más repetidos y las canciones que te gustan o has vetado.
- La voz se genera en local. Los archivos del portal van directos de un aparato al otro.
- Las cámaras de pruebas miran el nombre del programa que tienes delante, y solo durante la prueba. Con `/titulos` miran también el título del navegador, que ni se guarda ni se envía.

## Por dentro

| Archivo | Qué es |
|---|---|
| `glados.py` | Ventana y terminal |
| `cerebro.py` | Personalidad y conversación con Claude |
| `acciones.py`, `comandos.py` | Lo que puede hacer, y los comandos `/` |
| `dibujo.py`, `wheatley.py`, `portal.py` | Lo que se ve |
| `movil.py` | El lado del PC del portal |
| `voz.py` | Voz con Piper |
| `sesion.py` | La sesión de DJ |
| `pruebas.py`, `ventanas.py` | Cámaras de pruebas |
| `render/` | De los modelos de Portal 2 a imágenes |
| `android/` | La app Portal |

`/canta` y `/skin` dependen de programas personales que no están aquí; sin ellos, avisan de que no los encuentran. Elegir música necesita [musica-escritorio](https://github.com/sayalero123-ops/musica-escritorio); pausar y saltar canciones funciona con cualquier reproductor.

## Créditos

Proyecto de fans, sin relación con Valve ni con Anthropic. Portal, GLaDOS, Wheatley y sus diseños son de Valve. La voz es el modelo de Piper [`es_ES-glados-medium`](https://huggingface.co/csukuangfj/vits-piper-es_ES-glados-medium), de la comunidad, y se descarga aparte. En el vídeo, el lado del PC se grabó sobre un fondo neutro y la notificación del móvil está dibujada.

## Licencia

© 2026 sayalero123-ops. Con licencia [CC BY-NC-SA 4.0](LICENSE): puedes usarlo, cambiarlo y compartirlo **sin fines comerciales**, citando el origen y con tus cambios bajo la misma licencia.

La carpeta `render/` va aparte, con [GPL 3.0 o posterior](render/LICENSE), porque usa Blender. Tampoco cubre lo que es de Valve (ni lo que se ve de Portal 2 en `docs/`), ni la voz de Piper, ni el Gradle Wrapper de `android/`, que es de Gradle con licencia Apache 2.0.
