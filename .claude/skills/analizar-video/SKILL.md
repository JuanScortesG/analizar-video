---
name: analizar-video
description: Analiza un video (YouTube, TikTok, Instagram o archivo local) en dos modos. ENTENDER — resumen/informe o respuesta a dudas puntuales ("¿qué dice en 2:13?", "resume este video"). ESTUDIAR — cómo está hecho para replicar la técnica en animaciones propias: timing y espaciado, física, anatomía y diseño de personaje, arte y paleta, ambiente, cámara, edición y sonido, con ficha técnica y prompts de IA listos. Úsala cuando el usuario comparte un video o enlace y pide verlo, resumirlo, transcribirlo, preguntar algo de él, o estudiar/analizar su animación, estilo, movimiento o "cómo lo hicieron". Analyze a video: summarize, answer questions, or study its animation craft.
---

`scripts/analizar.py` saca la materia prima; `scripts/estudio.py` mide (planos, timing, cámara, paleta, audio, seguimiento). **Tú escribes** el informe o el estudio, mirando hojas de contacto y fotogramas: no ves el video en movimiento, así que todo juicio sobre movimiento sale de secuencias de fotogramas y de las medidas.

## 0. Elegir modo

| El usuario pide… | Modo |
|---|---|
| resumen, de qué trata, transcripción, "¿qué pasa / qué dice en X?", dato puntual | **Entender** |
| cómo está animado/hecho, estudiar el estilo, timing, física, anatomía, ambiente, "quiero hacer algo así" | **Estudiar** |

Si pide las dos cosas, corre Estudiar (incluye todo lo de Entender).

## 1. Preflight

`<skill_dir>` = carpeta de este SKILL.md; usa siempre rutas absolutas.
`<python>` = intérprete con `faster-whisper`, `yt-dlp` y `numpy`. Orden: `$ANALIZAR_PYTHON`; el venv que diga el usuario; `<skill_dir>/.venv`. Si ninguno sirve, pregunta. Di cuál usaste.

```
ffmpeg -version ; ffprobe -version ; <python> -c "import faster_whisper, numpy, yt_dlp"
```

Falta algo → **pregunta antes de instalar**: `winget install Gyan.FFmpeg`, y un venv con `pip install -r <skill_dir>/requirements.txt`. El primer uso de Whisper descarga el modelo `small` (~480 MB). Sin OpenCV ni Pillow: todo es numpy + ffmpeg.

## 2. Extraer

```
<python> "<skill_dir>/scripts/analizar.py" "<URL o ruta a .mp4>" --mode entender|estudiar
         [--out-dir DIR] [--quality 480|720|1080|best] [--start S --end S] [--language es]
         [--model small|medium] [--force-whisper] [--no-transcript] [--max-frames N] [--cleanup]
         [--cookies-from-browser chrome | --cookies FILE]
```

- Salida: `--out-dir`, si no `$ANALIZAR_OUTPUT`, si no `./analizar-video-output/<id>/`. Fuera de OneDrive/git y de `.claude/skills`.
- Archivos: `metadata.json`, `video.mp4` (no se copia si es local), `audio.mp3`, `transcript.txt`, `transcript_timed.txt` (`[s] texto`), `words.json` (Whisper: tiempo por palabra), `frames/frame_NNN_fFFFFF_tSSS.SSSs.jpg` (número de fotograma **y** tiempo exactos).
- `entender`: 480p, 24 keyframes. `estudiar`: 1080p, 40 keyframes, guarda el video y corre `estudio.py auto` (ver §4).
- URL mala/privada → `metadata failed: <error de yt-dlp>`: díselo tal cual. Cookies: **pregunta antes**.

## 3. Modo ENTENDER

**Informe** (resumen, "de qué va"): lee `metadata.json` y la transcripción, mira los fotogramas y átalos a las líneas de `transcript_timed.txt` por tiempo. Escribe `summary.md` en la carpeta de salida: idea central en un párrafo, puntos clave con timestamps, qué aportan las imágenes (texto en pantalla, demos). Di qué método de transcripción se usó (`transcript_method`).

**Pregunta puntual**: responde solo eso, con el timestamp y la prueba (cita de la transcripción o el fotograma). Si la respuesta depende de un momento que los keyframes no cubren, saca más: `estudio.py frames OUT --from F --to F` (fotogramas a resolución completa) o `--start/--end` en `analizar.py`.

`no_speech: true` → no hay voz (música o silencio): dilo y trabaja con imágenes, título y descripción. Todo lo que afirmes debe salir de la transcripción, un fotograma o la descripción.

## 4. Modo ESTUDIAR

### 4.1 Lo automático (`estudio.py auto`, ya corrido por `--mode estudiar`)

En `OUT/estudio/`:
- `auto.json` — resumen: fps, nº de planos, cortes/min, duración de planos, dibujos por segundo, paleta global, BPM.
- `shots.json` — por plano: fotogramas, segundos, `drawings_per_sec` + `on_twos_hint` (en 1s/2s/3s), holds, energía de movimiento, cámara (paneo/tilt/temblor), hoja.
- `shotNN_fA-B.jpg` — **hoja de contacto por plano** (todos los fotogramas si es corto, si no 18 repartidos; cada viñeta lleva `fNNN t.s`). Es tu forma principal de "ver" el movimiento.
- `motion.png` (energía de movimiento + cortes), `palette.png/json` (paleta global y por plano, valores, saturación, cálido/frío), `audio.png/json` (onsets, BPM, % de cortes sobre un golpe vs. el azar).

Con muchos planos (>15), no abras todas las hojas: elige por `shots.json` (los más largos, los de más energía, los que piden las lentes).

### 4.2 Lo dirigido (tú eliges qué medir)

Tras mirar las hojas, profundiza en 2–4 momentos clave:

```
estudio.py sheet  OUT --from F --to F [--step 1] [--cols 6] [--width 300] [--crop x,y,w,h]   # cada fotograma
estudio.py onion  OUT --from F --to F [--step 2] [--crop x,y,w,h]   # papel cebolla: arcos y espaciado
estudio.py frames OUT --from F --to F [--crop x,y,w,h]              # stills a resolución completa (anatomía, línea)
estudio.py track  OUT --from F --to F --box x,y,w,h [--scale-px PX --scale-unit m]
```

- `onion` resta el fondo estático: con la cámara quieta muestra arcos claros; si la cámara se mueve, recorta al sujeto (`--crop`) o usa `track`.
- Coordenadas en **píxeles del video original** (míralas en un still de `frames`). `F` = número de fotograma de los nombres.
- `track` sigue una caja (cadera, cabeza, objeto): CSV, `_spacing.jpg` (puntos de espaciado sobre el fotograma), `_speed.png`, y JSON con segmentos de movimiento + **easing** (lineal / ease-in / ease-out / ease-in-out), aceleración vertical (parábola), contactos y **rebotes** (alturas y restitución). `--scale-px` = cuántos px mide 1 metro (o 1 "altura de cuerpo" con `--scale-unit cuerpo`) para convertir a unidades reales y comparar con 9.81 m/s².
- Las posiciones son **en pantalla**: si la cámara sigue al personaje, el movimiento medido es relativo a la cámara. Cruza con `camera` del plano antes de hablar de física.
- Si dice `lost_at_frame`, el seguimiento se perdió (giro, oclusión, blur): vuelve a lanzar desde ahí con una caja nueva. Nunca reportes medidas de tramos perdidos.

### 4.3 Las lentes

Lee **solo** las que pida el usuario (si no dice, todas, en este orden). Cada una trae qué mirar, qué medir y con qué comando:

1. `references/lentes/animacion-fisica.md` — timing, espaciado, arcos, principios, peso, gravedad, ciclos.
2. `references/lentes/personaje-anatomia.md` — proporciones, silueta, construcción, articulaciones, expresión.
3. `references/lentes/arte-ambiente.md` — paleta, valores, línea, render, capas, parallax, luz, atmósfera.
4. `references/lentes/camara-edicion-sonido.md` — planos, ritmo de cortes, movimientos de cámara, sincronía con audio.

### 4.4 La entrega

Escribe `estudio.md` en la carpeta de salida siguiendo `references/plantilla-estudio.md`: ficha técnica neutral (medidas con su evidencia: fotograma, hoja o gráfica) + **prompts de IA** según `references/prompts-ia.md`. Si el usuario tiene carpeta de proyecto de animación, copia `estudio.md` y las imágenes clave a `<proyecto>/referencias/<tema-o-autor>/` (pregunta la ruta la primera vez).

Reglas del estudio:
- Separa **medido** (números del script) de **observado** (lo que ves en hojas) de **inferido** (cómo crees que se hizo). Marca cada afirmación.
- Detecta el origen: dibujo a mano, 3D, cut-out, **video generado por IA** (la descripción lo suele decir; señales: morphing de detalles, manos/caras que cambian entre fotogramas, física "flotante", todo en 1s con blur de movimiento). Cambia qué se puede aprender y cómo se escriben los prompts.
- Se estudia la **técnica**, no se copia la obra: los prompts describen estilo, movimiento y cámara con palabras propias; no nombres personajes, marcas ni artistas como objetivo a imitar.

## Transcripción

- **Subtítulos primero** (solo YouTube): manuales, si no `*-orig`; idioma base (`es-US` → `es`); con varias pistas y sin idioma no adivina y usa Whisper (`--language XX` elige).
- **Whisper** sin subtítulos (siempre en TikTok/Instagram/local) o con `--force-whisper`; da tiempos por palabra. `--model medium` si el texto sale mal en no-inglés (pregunta antes: descarga ~1.5 GB).
- TikTok suele traer música: si la transcripción parece letra de canción o está vacía, dilo.

## Videos largos

- Whisper `small` en CPU ≈ 0.5× tiempo real. Avisa la estimación antes en videos no-YouTube largos y ofrece `--start/--end`.
- En Estudiar, limita a los tramos que importan (`--start/--end`): 1080p + análisis por fotograma de un video de 20 min es lento y no aporta.
- Resume transcripciones largas por trozos de ~5 000 caracteres y luego une.

## Problemas conocidos

| Síntoma | Causa → arreglo |
|---|---|
| `metadata failed` / 403 / bot-check | yt-dlp viejo (`pip install -U yt-dlp`) o post privado → cookies (pregunta) |
| `video download failed` | Privado/eliminado o yt-dlp viejo |
| `cuda failed, cpu fallback: … cublas64_12.dll` | GPU visible sin librerías CUDA → CPU int8, solo más lento |
| `drawings_per_sec` ≈ fps en algo claramente "en 2s" | Cámara, partículas o grano mueven todo el cuadro: confírmalo con `sheet --crop` sobre el personaje |
| `casi todo en 1s (… 24 fps convertido a 30)` | Pulldown de TikTok, no una decisión de animación |
| Cortes de más en destellos o barridos de primer plano | Revísalos en la hoja; el detector busca imágenes nuevas que se mantienen |
| `camera` dice paneo pero es el personaje | Es el movimiento global dominante: un personaje grande lo engaña; verifícalo en la hoja |
| `track` con `lost_at_frame` | Giro/oclusión/blur: relanza desde ese fotograma con caja nueva, más grande o en otra parte del cuerpo |
| `estudio_auto` lento | Análisis por fotograma en CPU (~25–40 ms/fotograma con la CPU libre): usa `--start/--end` |
| Instagram sin `duration` / formato raro | El script usa ffprobe y selectores por plataforma |
| Mojibake en consola | Solo consola; archivos UTF-8. `PYTHONIOENCODING=utf-8` |

Al terminar, borra `video.mp4`/`audio.mp3` si el usuario no los quiere (`--cleanup` en Entender).
