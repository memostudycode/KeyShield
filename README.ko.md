<p align="center"><a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <strong>한국어</strong> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a></p>

![KeyShield](.assets/KeyShield_cover.png)

<p align="center">
  <a href="https://github.com/memostudycode/KeyShield/releases/latest"><img alt="GitHub release" src="https://img.shields.io/github/v/release/memostudycode/KeyShield?style=flat-square&logo=github&color=7357cc"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="README_detailed.md#git-pre-commit-hook-setup"><img alt="Git pre-commit" src="https://img.shields.io/badge/Git-pre--commit-e44834?style=flat-square&logo=git&logoColor=white"></a>
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/License-Apache_2.0-13856b?style=flat-square"></a>
</p>

# KeyShield

**실수로 코드에 넣은 API 키를 커밋 전에 찾아보세요.**

- 🔔 **파일을 저장하면** 로컬 모니터가 파일 경로, 서비스 제공업체, 일부를 가린 키를 데스크톱 알림으로 보여 줍니다.
- 🛑 **커밋 전에는** 별도로 설치한 [Git 훅](README_detailed.md#git-pre-commit-hook-setup)이 스테이징된 내용을 검사하고 키 패턴이 발견되면 커밋을 차단합니다.
- 🔎 **풀 리퀘스트에서는** 선택 사항인 [GitHub Actions 워크플로](README_detailed.md#github-actions-pull-request-scan)가 변경된 파일을 검사하고 키 값을 노출하지 않고 결과를 보고합니다.

KeyShield는 [알려진 키 형식](README_detailed.md#supported-providers)을 기준으로 검사하므로 키를 놓치거나 일반 텍스트를 키로 잘못 인식할 수 있습니다. 모니터는 알림만 보내며 파일을 수정하거나 푸시를 차단하지 않습니다.

## 빠른 시작

Python 3.10 이상에서 가상 환경을 활성화한 뒤 다음 명령을 실행하세요.

```sh
git clone https://github.com/memostudycode/KeyShield.git
cd KeyShield
python -m pip install .
```

감시할 폴더에서 `keyshield-monitor`를 실행하세요. Tkinter와 데스크톱 환경이 필요합니다. [테스트용 키로 체험하기](TRY_ME.md#test-1-real-time-file-monitor-venv-required).

로컬에서 텍스트의 키를 가리려면 `keyshield-web`을 실행하고 [127.0.0.1:8000](http://127.0.0.1:8000)을 여세요.

[데모](TRY_ME.md) · [기술 문서](README_detailed.md) · [소식](NEWS.md) · [기여 방법](CONTRIBUTING.md) · [행동 강령](CODE_OF_CONDUCT.md) · [지원](SUPPORT.md) · [취약점 신고](SECURITY.md)

---

🏁 **2026 AMD Developer Hackathon: ACT III**에서 처음으로 KeyShield를 만들었습니다. 데모용 가짜 키까지 훅이 찾아내는 바람에 제 커밋도 막혔어요.

[해커톤 당시 README](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/README.md) · [발표 자료](https://github.com/memostudycode/KeyShield/blob/9bd617c0b067ca097197222f71e2a50d9abeb73b/KeyShield_Slide_Deck.pdf)
