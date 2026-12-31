# Changelog

## 2.0.0 — 2026-12-30
- Dos modos: **Entender** (informe + preguntas puntuales) y **Estudiar** (análisis técnico para animación).
- Acepta archivos locales además de URLs; `--quality 480|720|1080|best`.
- Fotogramas nombrados con número de fotograma y tiempo exacto (`frame_NNN_fFFFFF_tSSS.SSSs.jpg`).
- Whisper con tiempos por palabra (`words.json`).
- Nuevo `scripts/estudio.py` (solo numpy + ffmpeg): detección de planos, dibujos/s (en 1s/2s/3s), cámara, storyboard, hojas de contacto, papel cebolla, stills, seguimiento con espaciado/easing/gravedad/rebotes, paleta y valores, audio (onsets, BPM, sincronía con cortes).
- Lentes de estudio en `references/lentes/`, plantilla de estudio y guía de prompts de IA.
- Arreglos: ya no usa `duration=60` por defecto, no inventa timestamps `t=0`, no depende de una ruta de venv fija.

## 1.0.0 — 2026-10-19
- YouTube/TikTok/Instagram → transcripción (subtítulos o Whisper), keyframes, resumen.
