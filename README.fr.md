<p align="center"><a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> · <strong>Français</strong></p>

![KeyShield](.assets/KeyShield_cover.png)

<p align="center">
  <a href="https://github.com/memostudycode/KeyShield/releases/latest"><img alt="GitHub release" src="https://img.shields.io/github/v/release/memostudycode/KeyShield?style=flat-square&logo=github&color=7357cc"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="README_detailed.md#git-pre-commit-hook-setup"><img alt="Git pre-commit" src="https://img.shields.io/badge/Git-pre--commit-e44834?style=flat-square&logo=git&logoColor=white"></a>
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/License-Apache_2.0-13856b?style=flat-square"></a>
</p>

# KeyShield

**Repérez les clés API oubliées dans votre code avant le commit.**

- 🔔 **À l’enregistrement**, le moniteur local affiche une notification avec le chemin du fichier, le fournisseur et la clé masquée.
- 🛑 **Avant chaque commit**, le [hook Git](README_detailed.md#git-pre-commit-hook-setup) facultatif vérifie le contenu de l’index et bloque le commit s’il détecte une correspondance.
- 🔎 **Lors d’une pull request**, le [workflow GitHub Actions](README_detailed.md#github-actions-pull-request-scan) facultatif analyse les fichiers modifiés et signale les résultats sans afficher les clés.

KeyShield reconnaît des [formats de clés connus](README_detailed.md#supported-providers). Certaines clés peuvent lui échapper et de fausses alertes sont possibles. Le moniteur se limite aux alertes : il ne modifie aucun fichier et ne bloque pas `git push`.

## Démarrage rapide

Avec Python 3.10 ou une version ultérieure, activez votre environnement virtuel, puis exécutez :

```sh
git clone https://github.com/memostudycode/KeyShield.git
cd KeyShield
python -m pip install .
```

Lancez `keyshield-monitor` dans le dossier à surveiller. Il vous faut Tkinter et une session graphique. [Faites un essai avec une clé fictive](TRY_ME.md#test-1-real-time-file-monitor-venv-required).

Pour masquer les clés d’un texte en local, lancez `keyshield-web` et ouvrez [127.0.0.1:8000](http://127.0.0.1:8000).

[Démo](TRY_ME.md) · [Guide technique](README_detailed.md) · [Actualités](NEWS.md) · [Contribuer](CONTRIBUTING.md) · [Code de conduite](CODE_OF_CONDUCT.md) · [Assistance](SUPPORT.md) · [Signaler une vulnérabilité](SECURITY.md)

---

🏁 J’ai créé KeyShield pour l’**AMD Developer Hackathon : ACT III en 2026**. Le hook a repéré les clés fictives de la démo et a même bloqué mon propre commit !

[README du hackathon](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/README.md) · [Diaporama d’origine](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/KeyShield_Slide_Deck.pdf)
