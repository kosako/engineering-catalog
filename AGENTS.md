# Agent 向けの決まり

product の設計を確かめに来たなら、[docs/production-readiness.md](docs/production-readiness.md) を開く。この file は、この repo を直すときに読む。

## 言語

- 対話と docs は日本語を既定にする。文は「する」「しない」で言い切り、1 文は 120 字までにする。

## この repo について

- 目的と版の約束は [README.md](README.md)、観点ごとの行き先と持たないものは [docs/README.md](docs/README.md) にある。
- 文の水準は、個人の規模に抑えず、業界や会社にも依らない production の大元に置く。product の性質に合わせた調整は、
  大元と分けて「省く、足す」に書く。
- 1 つの事実は 1 か所に書き、ほかは ID か link で指す。
- docs では engineering-catalog か Engineering Catalog と書き、「catalog」とだけ略さない。agent-tools の
  catalog (asset の登録の一覧) と混同するため。

## 層と向き

| 層 | 置き場 | 役割 |
| --- | --- | --- |
| 1 考え方 | `docs/principles.md` | なぜそうするか |
| 2 要求 | `docs/requirements/` | 合否のある条件と、性質の定義 |
| 3 指針 | `docs/guidelines/` | 場面ごとの勧め。合否は無い |
| 4 技術 | `docs/technologies/` | 選んだ道具と、その役割 |
| 5 組み合わせ | `docs/bundles/`、`actions/`、`templates/` | ある stack で、要求をどう満たすか |
| 6 入口と検査 | ほかの全部 | どこから読むか、この repo が崩れていないか |

- 名前を挙げてよいのは、同じ番号か小さい番号の層だけにする。path も、入口の問いのように外側が付けた番号も同じに扱う。
- 組み合わせの名前は層 5 と 6 だけ、ほかの repo の名前は層 6 だけに書く。`scripts/check_docs.py` は、今ある名前がそのまま書いてある所を見る。
- 組み合わせを増やすときは、文書、部品、template、見本 (`tests/fixtures/<名前>/`)、部品の test を足し、次を直す。`README.md`、`docs/README.md`、
  `docs/bundles/README.md`、`copier.yml`、`scripts/tests/test_promises.py`、`.github/` の `self-check.yml`、`repo-baseline.json`、`dependabot.yml`。
  層 1 から 4 は変えない。例外は、部品が満たすとある条件を満たさないとき。その要求の「今の状態」だけを直す。

## 指針の形

````md
# design.failure-handling

- 開くとき: 性質 `external`。取り消せない操作を足すとき
- 考え方: DP-13

(何を決める指針かを 1 文か 2 文で)

## 守ること

1. 外を呼ぶ所に、1 回の期限を書く。(見た 2)
   - test: 応答しない相手を渡すと、期限で終わる。

## 当てない場面

## 省く、足す

## (話題の節。すること、理由、例)

## 出どころ
````

- 「守ること」は 10 個までで、file の頭から 50 行以内で終える。1 つずつに、確認の種別 (`機械`、`test`、`記録`、`review`) を付ける。
- 資料、product、判断のどれかの根拠を示せる文だけを書く。n 個の product で見た文には「(見た n)」、この repo の選択には理由と
  「(判断)」を付ける。ラベルの無い文は「出どころ」の資料が支える。資料は、開いて読んだものだけを載せる。例や手順の長い節では、頭に「この節は、…を見て書いた」と書けば、文ごとのラベルの代わりになる。指針の全体なら「この指針は、」と書く。「守ること」では代わりにせず、上の決まりのまま、項目ごとにラベルを付けるか資料で支える。文ごとに付けると、長い説明が読みにくくなるためである。(判断)
- 入口の問いか、出した後のきっかけから引かれない指針は置かない。問いは 25 を上限にし、足すときは 1 つ外す。(判断)

## public safety

- この repo は public。tracked な file はすべて公開してよいものとして扱う。
- product の名前は、public なものでも書かず、見た数だけを書く。評価の結果と product ごとの構成の概要は、repo の外に置く。
- 計画、進捗の記録、private な参照先は repo の外で管理する。手元の参照先は `.agent-context.local.md` に置く。
- `.agent-context.local.md` は git で追跡しない、user が持つ file。agent は書き換えず、中の private な参照先を
  tracked な file に写さない。
- secret、local の path、machine に固有のデータを足さない。

## 開発

- 変更は Issue ごとに小さく保ち、関係の無い整理を混ぜない。
- README の「版の約束」にある名前と番号は付け替えない。要求の条件と `DP-n` は最後に足し、外すときも番号を残す。
- 外部の action は full SHA で pin し、版を comment に書く (例: `actions/checkout@<40 桁の SHA> # v7.0.1`)。zizmor が、tag の pin と、
  版の comment の食い違いを落とす。comment が無いことは見ないので、review で見る。
- この repo が使う道具の版は、root の `uv.lock` が持つ。版を出す前に、Dependabot が上げない 2 つを手で直す。uv の版 (部品と `self-check.yml`) と、組み合わせの文書の command が指す版。
- `actions/checkout` を上げる Dependabot の PR は、template の同じ pin とずれるので、CI が落ちるのが正しい。merge せず、同じ SHA と版の comment を `self-check.yml` と template の全部に書く PR を別に出す。それが入ったら、Dependabot の PR は閉じる。
- `.github/repo-baseline.json` の `required_checks` は、default branch が必須にする check の名前の一覧。CI の job の
  名前を変える・消すときは、同じ変更で一覧も直す。

## 確かめ方

```sh
scripts/check.sh   # uv と Node.js 26 が要る
```

CI の job `self-check` も同じ script を走らせる。手元で token なしに動かすと、版の comment の食い違いの監査だけは飛び、CI で見る。
