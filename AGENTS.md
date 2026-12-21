# Agent 向けの決まり

## 言語

- 対話と docs は日本語を既定にする。

## この repo について

- engineering-catalog は、技術の選定、品質の基準、共有の CI の部品と template を、複数の個人 product で
  再利用するための repo。目的と持つもの・持たないものは [README.md](README.md) にある。
- 文の水準は、個人の規模に抑えず、業界や会社にも依らない production の大元に置く。product の性質に合わせた調整
  (個人で使う product で省く、特定の業界で足す) は、大元と分けて書く。
- docs では engineering-catalog か Engineering Catalog と書き、「catalog」とだけ略さない。agent-tools の
  catalog (asset の登録の一覧) と混同するため。

## public safety

- この repo は public。tracked な file はすべて公開してよいものとして扱う。
- private な product の名前、評価の結果、product ごとのアーキテクチャの概要は repo に入れない。repo の外に置く。
- 計画、進捗の記録、private な参照先は repo の外で管理する。手元の参照先は `.agent-context.local.md` に置く。
- `.agent-context.local.md` は git で追跡しない、user が持つ file。agent は書き換えず、中の private な参照先を
  tracked な file に写さない。
- secret、local の path、machine に固有のデータを足さない。

## 開発

- 変更は Issue ごとに小さく保ち、関係の無い整理を混ぜない。
- 外部の action は full SHA で pin し、版を comment に書く (例: `actions/checkout@<40 桁の SHA> # v7.0.1`)。
  CI の zizmor が、tag の pin と、版の comment の食い違いを落とす。版の comment が無いことは見ないので、review で見る。
  zizmor の版は Dependabot が上げないので、手で上げる (`self-check.yml` の zizmor の版を全部揃える)。
- template の `ci.yml` の、目印の comment の行 3 つ (部品の pin の行のすぐ上と下、部品の step の最後) は、文も位置も
  変えない。変えると、Dependabot が先に pin を上げた product や、部品の step の下に自分の job がある product で、
  `copier update` が競合する (`docs/bundles/python-uv.md` の「目印の行」)。CI の `check_rendered_python_uv.py` が確かめる。
- `.github/repo-baseline.json` の `required_checks` は、default branch が必須にする check の名前の一覧。CI の job の
  名前を変える・消すときは、同じ変更で一覧も直す。

## 確かめ方

```sh
uv run --no-project --with markdown-it-py==4.2.0 -- python -I -B -m unittest discover -s scripts/tests -v
python3 -I -B scripts/self_check.py
uv run --no-project --with markdown-it-py==4.2.0 -- python -I -B scripts/check_requirements.py
uv run --no-project --with pyyaml==6.0.2 --with markdown-it-py==4.2.0 -- python -I -B -m unittest discover -s checks/ci-evidence/tests -v
uvx --from zizmor==1.33.1 zizmor --min-severity medium .
```

手元で zizmor を token なしで動かすと、版の comment の食い違いの監査 (GitHub の API を読む) は飛びます。その監査は CI で見ます。
