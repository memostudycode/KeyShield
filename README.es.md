<p align="center"><a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <strong>Español</strong> · <a href="README.fr.md">Français</a></p>

![KeyShield](.assets/KeyShield_cover.png)

<p align="center">
  <a href="https://github.com/memostudycode/KeyShield/releases/latest"><img alt="GitHub release" src="https://img.shields.io/github/v/release/memostudycode/KeyShield?style=flat-square&logo=github&color=7357cc"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="README_detailed.md#git-pre-commit-hook-setup"><img alt="Git pre-commit" src="https://img.shields.io/badge/Git-pre--commit-e44834?style=flat-square&logo=git&logoColor=white"></a>
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/License-Apache_2.0-13856b?style=flat-square"></a>
</p>

# KeyShield

**Detecta las claves de API que se te hayan colado en el código antes de hacer un commit.**

- 🔔 **Al guardar un archivo**, el monitor local muestra una alerta de escritorio con la ruta, el proveedor y la clave enmascarada.
- 🛑 **Antes de cada commit**, el [hook de Git](README_detailed.md#git-pre-commit-hook-setup) opcional revisa el contenido preparado y bloquea el commit si encuentra una coincidencia.
- 🔎 **En las solicitudes de incorporación de cambios**, el [flujo opcional de GitHub Actions](README_detailed.md#github-actions-pull-request-scan) revisa los archivos modificados e informa de los hallazgos sin mostrar las claves.

KeyShield busca [formatos de clave conocidos](README_detailed.md#supported-providers). Puede pasar por alto algunas claves o generar falsas alarmas. El monitor solo avisa: no modifica archivos ni bloquea `git push`.

## Inicio rápido

Con Python 3.10 o posterior y un entorno virtual activo, ejecuta:

```sh
git clone https://github.com/memostudycode/KeyShield.git
cd KeyShield
python -m pip install .
```

Ejecuta `keyshield-monitor` en la carpeta que quieras vigilar. Necesitas Tkinter y una sesión de escritorio. [Pruébalo con una clave ficticia](TRY_ME.md#test-1-real-time-file-monitor-venv-required).

Para enmascarar claves en un texto de forma local, ejecuta `keyshield-web` y abre [127.0.0.1:8000](http://127.0.0.1:8000).

[Demo](TRY_ME.md) · [Guía técnica](README_detailed.md) · [Novedades](NEWS.md) · [Cómo contribuir](CONTRIBUTING.md) · [Código de conducta](CODE_OF_CONDUCT.md) · [Ayuda](SUPPORT.md) · [Informar de una vulnerabilidad](SECURITY.md)

---

🏁 Creé KeyShield para el **AMD Developer Hackathon: ACT III de 2026**. El hook detectó las claves ficticias de la demo y ¡hasta me bloqueó mi propio commit!

[README del hackatón](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/README.md) · [Presentación original](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/KeyShield_Slide_Deck.pdf)
