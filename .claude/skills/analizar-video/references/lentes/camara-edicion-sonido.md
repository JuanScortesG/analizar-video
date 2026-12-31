# Lente 4 — Cámara, edición y sonido

Objetivo: la gramática del video: qué planos usa, cuánto duran, cómo se mueve la cámara y cómo encaja todo con el audio.

## Edición

| Aspecto | Qué anotar | Cómo |
|---|---|---|
| Lista de planos | `# | fotogramas | segundos | tipo de plano | qué pasa` | `shots.json` + hojas |
| Ritmo | cortes/min, duración media/mediana/mín/máx; ¿acelera hacia el clímax? | `auto.json` → `summary`, `motion.png` |
| Tipo de corte | Seco, match cut (forma o movimiento continúa), barrido, fundido, corte en movimiento | `sheet` de ±4 fotogramas alrededor de cada corte |
| Estructura | Gancho (primeros 1–3 s), desarrollo, clímax, remate; dónde está el plano más largo | `shots.json` |

## Cámara

| Aspecto | Qué anotar | Cómo |
|---|---|---|
| Tamaño de plano | gran general, general, medio, primer plano, detalle | hojas |
| Ángulo | picado, contrapicado, cenital, holandés | hojas |
| Movimiento | paneo, tilt, travelling, dolly/zoom (el fondo crece o decrece), seguimiento, temblor | `shots.json` → `camera`, `camera_px`; confirma en la hoja |
| Lente / profundidad | Gran angular (distorsión) vs tele (fondo comprimido), desenfoque de fondo | stills |
| Velocidad | Cámara lenta (blur largo, muchos dibujos), speed ramp | `motion.png` + hojas |

`camera` es el movimiento global dominante; si un personaje llena el cuadro puede confundirlo. Siempre confírmalo en la hoja.

## Sonido

| Aspecto | Qué anotar | Cómo |
|---|---|---|
| Tipo de audio | voz, música, efectos, silencio; transcripción si hay voz | `transcript_timed.txt`, `no_speech` |
| Tempo | BPM estimado (y su confianza) | `audio.json` → `bpm_estimate`, `bpm_confidence` |
| Golpes | onsets (golpes de efecto, beats) en fotogramas | `audio.json` → `onset_frames`, `audio.png` |
| Sincronía | ¿Los cortes caen en golpes? Compara `cuts_on_onset_pct` con `chance_level_pct` (si son parecidos, la coincidencia es azar) | `audio.json` |
| Picos | Momentos más fuertes y qué pasa en imagen en ese fotograma | `loudest_moments_s` + `sheet` |
| Diálogo | Frases clave con su tiempo; tiempo por palabra para lip-sync | `words.json` |

## Salida para la ficha

- Tabla de planos resumida (solo los relevantes si son más de 15) y la **plantilla de ritmo**: p. ej. "gancho 1.7 s → ráfaga de 0.3–0.9 s → plano largo de 6 s → ráfaga → remate".
- Reglas de cámara del estilo.
- Mapa de sincronía audio-imagen: qué golpes se usan para cortes o impactos.
