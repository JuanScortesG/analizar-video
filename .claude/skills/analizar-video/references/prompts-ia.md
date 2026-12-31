# Cómo escribir los prompts de IA del estudio

Los prompts **traducen las medidas** del estudio a lenguaje de generación. Sirven para herramientas de imagen (personaje, fondo, estilo) y de video (Kling, Seedance, Veo, Runway, Higgsfield, etc.). Escríbelos en **inglés** (las herramientas responden mejor) y añade debajo una línea en español con qué controla cada uno.

## Reglas

- **Técnica, no copia**: describe estilo, forma, color, movimiento y cámara con palabras propias. No pidas personajes, marcas, logos ni "al estilo de <artista/estudio>". Si el original es un personaje con derechos, inventa uno equivalente (rol, silueta, colores distintos).
- **Medidas → palabras concretas**: 
  - timing: "a 3-frame anticipation crouch, explosive 4-frame leap, long 12-frame ease-out landing";
  - gravedad: ~1 g → "heavy, grounded fall"; <0.6 g → "floaty, slow-motion drift"; rebote 0.3 → "dead thud, barely bounces";
  - cámara: paneo/tilt/seguimiento/temblor medidos → "camera tilts down following the fall", "handheld shake on impact";
  - ritmo: plano de 0.4 s → genera planos cortos y monta; no pidas 5 cortes en un solo clip de 5 s;
  - paleta: pon los 3–5 hex dominantes y la clave de valor ("low-key, 70% shadows, teal-and-amber").
- **Un prompt de video por plano** (duración real del plano, máx. lo que permita la herramienta). Los cortes se hacen en edición.
- Estructura de video: `[tipo de plano + ángulo] [sujeto + acción con timing] [cámara] [entorno + luz] [estilo/render] [física/peso] [ritmo]`.
- Estructura de imagen: `[sujeto/diseño] [pose] [composición] [entorno] [luz] [paleta] [render/línea/textura] [formato]`.
- Siempre un **negativo** con lo que el estudio detectó como fallo o que rompe el estilo (morphing, manos deformes, física flotante, texto, marcas de agua).
- Si la herramienta acepta fotograma inicial/final, sugiere cuáles (los `fNNN` de las poses clave) como referencia de **composición**, no para clonar el diseño.

## Bloques a entregar

1. **Hoja de estilo (imagen)** — 1 prompt que fije el look (paleta, línea, render, atmósfera) para usar como referencia en todo el proyecto.
2. **Personaje propio (imagen)** — 1–2 prompts: turnaround o pose clave con las proporciones y silueta medidas.
3. **Fondo/entorno (imagen)** — 1 prompt con capas, luz y atmósfera.
4. **Planos (video)** — 3–6 prompts de los planos más instructivos, cada uno con duración, timing y cámara medidos.
5. **Negativo común**.
6. **Montaje** — una línea con el ritmo de cortes a reproducir y dónde poner los golpes de audio.

Formato:

```text
[VIDEO · plano 4 · 4.0 s · 24 fps]
<prompt en inglés>
Negative: <...>
→ Controla: caída seguida por cámara, velocidad constante en pantalla, fondo vertical en streaks.
```
