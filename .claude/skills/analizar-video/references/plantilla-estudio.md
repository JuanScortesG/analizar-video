# Plantilla de `estudio.md`

Marca cada afirmación como **[M]** medido (número del script), **[O]** observado (visto en hoja/still) o **[I]** inferido. Cita la evidencia entre paréntesis: `(f182–f277, shot04)`, `(palette.json)`, `(caida.json)`.

```markdown
# Estudio: <título corto> — <autor/canal>
Fuente: <url> · <duración> s · <ancho>×<alto> @ <fps> fps · origen: <dibujo a mano | 3D | cut-out | IA (herramienta si se sabe) | mixto>
Fecha: <AAAA-MM-DD> · Lentes: <las usadas>

## En una frase
<qué hace bien este video y qué vale la pena aprender de él>

## Ficha técnica
### Ritmo y edición
- Planos: N · cortes/min · duración media/mediana/mín/máx [M]
- Plantilla de ritmo: ... [M/O]
- Tabla de planos clave: | # | fotogramas | s | plano/ángulo | cámara | qué pasa |

### Animación y física
- Ritmo de dibujo por plano (en 1s/2s) [M]
- Acciones clave: | acción | antic/acción/recup (f) | espaciado | arco | evidencia |
- Peso/gravedad/rebotes con unidades [M] y si es en pantalla o corregido por cámara

### Personaje
- Proporción (cabezas), silueta, formas base, rasgos, colores de identidad [O]
- Poses clave: `fNNN — ...`

### Arte y ambiente
- Paleta: `#hex (%)` ... · clave de valor · temperatura · saturación [M]
- Línea, sombreado, postproceso [O]
- Capas/parallax, luz, atmósfera, composición [M/O]

### Sonido
- Tipo de audio, BPM (confianza), sincronía cortes↔golpes vs azar [M]

## Reglas del estilo (biblia corta)
1. ...
2. ...
3. ...

## Qué replicar y cómo
- En animación propia (código / Remotion / Blender): duraciones en fotogramas, curvas de easing, capas y velocidades.
- Qué NO copiar (rasgos propios de la obra, errores de IA, etc.).

## Prompts de IA
(ver references/prompts-ia.md — personaje/estilo de imagen, uno por plano clave de video, negativos)

## Evidencia
Lista de archivos (hojas, stills, gráficas) usados, con ruta.

## Límites
Qué no se pudo medir y por qué (cámara que sigue al personaje, seguimiento perdido, compresión, etc.).
```
