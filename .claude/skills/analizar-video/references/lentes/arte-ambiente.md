# Lente 3 — Arte y ambiente

Objetivo: el "look": color, valor, línea, textura, y cómo está construido el espacio (capas, luz, atmósfera).

## Arte (render)

| Aspecto | Qué anotar | Cómo |
|---|---|---|
| Paleta | 6–10 colores globales con %; acento; cómo cambia por plano | `palette.png/json` (`global_`, `per_shot`) |
| Valores | Clave baja/alta (`luma_mean`), contraste (`contrast_std`), % sombras/luces | `palette.json` → `dark_pct`, `light_pct` |
| Temperatura | Cálido vs frío (`warm_pct`/`cool_pct`); ¿luz cálida y sombra fría? | `palette.json` + still |
| Saturación | `saturation_mean`; dónde se concentra el color saturado | `palette.json` + still |
| Línea | ¿Hay contorno? grosor, color (negro, color, ausente), variación | `frames --crop` a resolución completa |
| Sombreado | Cel (1–2 tonos duros), degradado, pintado, textura de grano | crop |
| Texturas / postproceso | Grano, halftone, aberración cromática, bloom, viñeta, blur de movimiento, desenfoque de fondo | stills de varios planos |

## Ambiente y composición

| Aspecto | Qué anotar | Cómo |
|---|---|---|
| Capas / parallax | Cuántos planos de profundidad; velocidad relativa (primer plano rápido, fondo lento) | `track` de dos cajas (primer plano y fondo) en el mismo tramo → compara `peak_speed_px_f` |
| Perspectiva atmosférica | ¿El fondo pierde contraste y se vuelve del color del aire? | Paleta del fondo vs primer plano (crop) |
| Luz | Dirección de la luz clave, contraluz, luces prácticas (ventanas, neones), sombras proyectadas | stills |
| Niebla, partículas, clima | Lluvia, polvo, chispas, humo: densidad y velocidad | `sheet --crop` |
| Composición | Regla de tercios, centrada, simetría; dónde cae la mirada; espacio negativo; formato vertical/horizontal | keyframes + stills |
| Escala | Cómo se transmite tamaño (personaje pequeño en fondo enorme, contrapicado) | stills |

## Salida para la ficha

- Bloque "Look": paleta con hex, clave de valor, temperatura, línea, sombreado, postproceso.
- Bloque "Espacio": capas con velocidades relativas, luz, atmósfera, composición tipo.
- Tres frases de "biblia de estilo" (lo que hay que respetar para que se vea igual de coherente).
