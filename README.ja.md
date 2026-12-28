<p align="center"><a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <strong>日本語</strong> · <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a></p>

![KeyShield](.assets/KeyShield_cover.png)

<p align="center">
  <a href="https://github.com/memostudycode/KeyShield/releases/latest"><img alt="GitHub release" src="https://img.shields.io/github/v/release/memostudycode/KeyShield?style=flat-square&logo=github&color=7357cc"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="README_detailed.md#git-pre-commit-hook-setup"><img alt="Git pre-commit" src="https://img.shields.io/badge/Git-pre--commit-e44834?style=flat-square&logo=git&logoColor=white"></a>
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/License-Apache_2.0-13856b?style=flat-square"></a>
</p>

# KeyShield

**コードに書き込んでしまった API キーを、コミット前に見つけます。**

- 🔔 **ファイルを保存すると**、ローカルの監視ツールがファイルのパス、サービス名、マスクしたキーをデスクトップ通知で知らせます。
- 🛑 **コミット前に**、任意で導入できる [Git フック](README_detailed.md#git-pre-commit-hook-setup) がステージ済みの内容を調べ、キーの形式に一致するとコミットを止めます。
- 🔎 **プルリクエストでは**、オプションの [GitHub Actions ワークフロー](README_detailed.md#github-actions-pull-request-scan) が変更されたファイルを調べ、キーの値を表示せずに結果を報告します。

KeyShield は[既知のキー形式](README_detailed.md#supported-providers)を照合するため、見落としや誤検出が起こり得ます。監視ツールは通知のみを行い、ファイルの書き換えやプッシュのブロックは行いません。

## クイックスタート

Python 3.10 以上の仮想環境を有効にして、次のコマンドを実行します。

```sh
git clone https://github.com/memostudycode/KeyShield.git
cd KeyShield
python -m pip install .
```

監視したいフォルダーで `keyshield-monitor` を実行します。Tkinter とデスクトップ環境が必要です。[ダミーキーで試す](TRY_ME.md#test-1-real-time-file-monitor-venv-required)。

テキスト内のキーをローカルでマスクするには、`keyshield-web` を実行し、[127.0.0.1:8000](http://127.0.0.1:8000) を開きます。

[デモ](TRY_ME.md) · [技術資料](README_detailed.md) · [お知らせ](NEWS.md) · [開発への参加](CONTRIBUTING.md) · [行動規範](CODE_OF_CONDUCT.md) · [サポート](SUPPORT.md) · [脆弱性の報告](SECURITY.md)

---

🏁 KeyShield を作ったのは **2026 年の AMD Developer Hackathon: ACT III** です。デモ用のダミーキーにフックが反応して、自分のコミットまで止められました。

[ハッカソン当時の README](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/README.md) · [発表スライド](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/KeyShield_Slide_Deck.pdf)
