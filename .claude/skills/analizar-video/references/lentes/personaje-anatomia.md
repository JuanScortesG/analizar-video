# Lente 2 — Personaje y anatomía

Objetivo: describir el diseño con medidas y formas, de modo que se pueda dibujar o promptear **un personaje propio con la misma lógica**, no una copia.

## Qué mirar y cómo medirlo

Saca 2–4 stills a resolución completa donde el personaje esté de cuerpo entero, de frente/perfil y en una pose extrema: `estudio.py frames OUT --from F --to F` (+ `--crop` para la cara).

| Aspecto | Qué anotar | Cómo |
|---|---|---|
| Proporciones | Altura en **cabezas** (realista ~7.5, heroico 8–9, estilizado 5–6, chibi 2–3); ancho de hombros en cabezas; largo de piernas vs torso | Mide en px en el still: cabeza (barbilla–coronilla) y altura total |
| Silueta | ¿Se lee en negro? Formas dominantes (triángulo invertido, pera, rectángulo); elementos que la rompen (capa, pelo, armas) | Mira el still entrecerrando / piensa en la mancha |
| Construcción | Formas base (esferas, cajas, cilindros), simplificación de manos/pies, nivel de detalle muscular | Still + crop |
| Rasgos y cara | Tamaño de ojos respecto a la cabeza, nariz/boca simplificadas, línea de mandíbula, máscaras | Crop de cara |
| Diseño de color del personaje | 2–3 colores de identidad (de `palette.json` del plano), acento | Paleta del plano donde domina |
| Rango articular | ¿Estira el cuerpo más allá de lo real? ¿Rigidez de 3D/rig? | `sheet` de una acción amplia; poses extremas |
| Pose y línea de acción | Curva C/S del cuerpo en poses clave, contrapposto, peso sobre qué pie | Stills de las poses clave del `sheet` |
| Expresión / actuación | Cambios de expresión, cuántos fotogramas dura cada expresión, gestos de manos | `sheet --crop` sobre la cara |
| Consistencia | ¿El modelo cambia entre planos? (en IA es común) | Compara stills de 3 planos |

## Salida para la ficha

- Ficha de diseño: `proporción (cabezas) | silueta | formas base | rasgos | colores de identidad | rango y poses`.
- Poses clave como lista: `fNNN — descripción de la pose y línea de acción`.
- Si el usuario anima con rig propio (ángulos por articulación), describe las poses clave en ángulos aproximados por segmento (torso, cabeza, brazo, antebrazo, muslo, pierna), medidos sobre el still.
