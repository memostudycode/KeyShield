<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a></p>

![KeyShield](.assets/KeyShield_cover.png)

<p align="center">
  <a href="https://github.com/memostudycode/KeyShield/releases/latest"><img alt="GitHub release" src="https://img.shields.io/github/v/release/memostudycode/KeyShield?style=flat-square&logo=github&color=7357cc"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="README_detailed.md#git-pre-commit-hook-setup"><img alt="Git pre-commit" src="https://img.shields.io/badge/Git-pre--commit-e44834?style=flat-square&logo=git&logoColor=white"></a>
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/License-Apache_2.0-13856b?style=flat-square"></a>
</p>

# KeyShield

**在提交代码前，发现误写进代码的 API 密钥。**

- 🔔 **保存文件时**，本地监控程序会弹窗提示，显示文件路径、服务商和脱敏后的密钥。
- 🛑 **提交前**，可选的 [Git 钩子](README_detailed.md#git-pre-commit-hook-setup) 会检查暂存区的内容，发现匹配项就会阻止提交。
- 🔎 **发起或更新拉取请求时**，可选的 [GitHub Actions 工作流](README_detailed.md#github-actions-pull-request-scan) 会检查改动的文件，报告中不会显示密钥值。

KeyShield 根据[已知的密钥格式](README_detailed.md#supported-providers)进行匹配，可能漏报或误报。监控程序只发出提醒，不会修改文件或阻止推送。

## 快速开始

使用 Python 3.10 或更高版本，激活虚拟环境后运行：

```sh
git clone https://github.com/memostudycode/KeyShield.git
cd KeyShield
python -m pip install .
```

在要监控的目录下运行 `keyshield-monitor`。需要 Tkinter 和图形桌面环境。[用模拟密钥试一试](TRY_ME.md#test-1-real-time-file-monitor-venv-required)。

要在本地对文本脱敏，请运行 `keyshield-web`，然后打开 [127.0.0.1:8000](http://127.0.0.1:8000)。

[演示](TRY_ME.md) · [技术文档](README_detailed.md) · [项目动态](NEWS.md) · [参与贡献](CONTRIBUTING.md) · [行为准则](CODE_OF_CONDUCT.md) · [获取帮助](SUPPORT.md) · [报告漏洞](SECURITY.md)

---

🏁 我在 **2026 年 AMD 开发者黑客松 ACT III** 上做出了最初的 KeyShield。准备演示时，连我自己的提交都被钩子拦下了，因为它识别出了示例里的假密钥。

[黑客松版 README](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/README.md) · [当时的演示文稿](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/KeyShield_Slide_Deck.pdf)
