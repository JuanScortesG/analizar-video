# Lente 1 — Animación y física

Objetivo: poder decir **cuántos fotogramas** dura cada cosa, **cómo se reparte** el movimiento entre ellos y **qué peso** transmite, con números.

## Qué mirar y cómo medirlo

| Aspecto | Pregunta | Herramienta | Qué anotar |
|---|---|---|---|
| Ritmo de dibujo | ¿En 1s, 2s, 3s, mezcla? | `shots.json` → `drawings_per_sec`, `on_twos_hint`, `hold_runs` | dibujos/s por plano; dónde cambia (acción rápida en 1s, reposo en 2s) |
| Timing de una acción | ¿Cuántos fotogramas tarda el golpe, salto, giro? | `sheet --from --to --step 1` | fotogramas de anticipación / acción / recuperación (p. ej. 6 / 3 / 10) |
| Espaciado | ¿Arranca lento y frena? ¿Golpe seco? | `track` → `segments[].ease`, `_spacing.jpg`, `_speed.png` | curva (ease-in/out/in-out/lineal), velocidad pico px/fotograma |
| Arcos | ¿La mano/cabeza viaja en curva o en línea? | `onion --step 2` o `_spacing.jpg` | forma del arco; si se "rompe" (línea recta = mecánico) |
| Anticipación | ¿Hay contra-movimiento antes de la acción? | `sheet` de los 8–12 fotogramas previos | dirección y duración |
| Follow-through / overlap | Pelo, capa, ropa, cola: ¿llegan después? | `sheet` / `onion` sobre el apéndice (`--crop`) | retardo en fotogramas respecto al cuerpo |
| Squash & stretch, smears | ¿Se deforma en impactos o velocidad? | `frames` a resolución completa en el pico de velocidad | % de estiramiento aproximado, smear o multiples |
| Holds | ¿Pausas para leer la pose? | `hold_runs`, `longest_hold_frames`, `motion.png` (valles) | duración de las pausas de pose |
| Peso / gravedad | ¿Cae como algo pesado o flota? | `track` → `vertical_physics.accel_y_*`, `--scale-px` | aceleración; con escala, comparación con 9.81 m/s² (`vs_earth_gravity`) |
| Rebotes | ¿Cuánta energía pierde? | `track` → `bounce_heights_px`, `restitution_height_ratio` | ratio por rebote (pelota de goma ~0.7–0.8; objeto pesado <0.3) |
| Ciclos | Caminar / correr / volar | `track` sobre cadera o cabeza → periodo entre mínimos; `sheet` de un ciclo | fotogramas por paso, rebote vertical (px o % de altura) |
| Inercia / arrastre | ¿Frena con deslizamiento? ¿Partículas con resistencia? | `track` del tramo final | ease-out fuerte = mucha inercia |

## Cómo convertir a unidades reales

- Escala: mide en un still algo de tamaño conocido (altura del personaje ≈ 1.75 m, puerta ≈ 2 m) → `--scale-px <px por metro>`; o usa `--scale-unit cuerpo` con px por altura de personaje.
- Gravedad: `accel_y_px_per_frame2` × fps² ÷ escala = m/s². <0.6 g se lee "flotante/lunar"; 1–1.5 g "pesado"; >2 g "cartoon con snap".
- La medición es **en pantalla**: si `camera` del plano indica tilt/paneo o el personaje no cambia de altura pese a caer, la cámara lo está siguiendo. Entonces la física se lee en el fondo (velocidad del fondo) y no en el personaje.

## Señales de video generado por IA

Todo en 1s con blur, deformaciones entre fotogramas (manos, armas, logos), aceleraciones que no encajan con una parábola (`parabola_fit_rms_px` alto), contactos sin impacto. Anótalo: el aprendizaje está en la **puesta en escena y el timing de los cortes**, no en la mecánica del cuerpo.

## Salida para la ficha

- Tabla de acciones clave: `acción | fotogramas (antic/acción/recup) | espaciado | arco | evidencia`.
- Números de física con su unidad y si son en pantalla o corregidos por cámara.
- 2–3 "reglas" del estilo, p. ej.: "anticipación corta (3–4 f) y recuperación larga (10–14 f) con ease-out fuerte".
