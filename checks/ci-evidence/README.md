# 点検 ci-evidence

product の commit が、engineering-catalog の要求をどこまで満たすかを、証拠をもとに出す点検です。判定は、採用した版の基準と
最新の版の基準に分けて出します。test が 0 件、全部 skip、別の commit の run、見送った条件は、合格に数えません。

## 動かし方

手元の engineering-catalog の clone で動かします。gh の今の認証を使い、GitHub の API は GET だけを呼びます。何も書き換えません。

```sh
git fetch --tags   # 最新の版を取り違えないため
uv run --no-project --with pyyaml==6.0.2 --with markdown-it-py==4.2.0 -- \
  python -I -B checks/ci-evidence/ci_evidence.py <owner/repo> [<commit の 40 桁の SHA>] [--json]
```

commit を省くと、default branch の先頭を見ます。`--json` を付けると、同じ中身を JSON で出します。

## 読むもの

| 読むもの | どこから | 何に使うか |
| --- | --- | --- |
| product の `.github/workflows/ci.yml` | GitHub の API (見る commit) | 部品の pin の SHA と、部品の入力 `format-check` |
| product の `.copier-answers.yml` | 同じ | template の版 (`_commit`) と答え (`format_check`)。表示と食い違いの確かめだけに使う |
| product の `.github/engineering-catalog.yaml` | 同じ | 見送り (`defer`) の記録 ([要求の README](../../docs/requirements/README.md#記録の-file-の形))。読むのは `exceptions` だけで、選定の記録 (`selection`) は読まない |
| engineering-catalog の要求の文書と部品 | この clone の tag | 版ごとの条件の番号 (`scripts/check_requirements.py` と同じ読み方) と、部品の入力の既定 |
| CI の結果 | GitHub の API | check `test` の成否、その run の commit、artifact `python-uv-ci-junit-test` の JUnit XML |

採用した版は、部品の pin の SHA を、この clone の tag に引き当てて決めます。pin の後ろの comment は使いません。最新の版は、
この clone の一番新しい版の tag です。remote の tag より古いときは、そのことを出します。

## 見る条件

| 条件 | 見方 |
| --- | --- |
| testing.ci-test-evidence 1 | 見る commit の check `test` が success か |
| testing.ci-test-evidence 2 | 同じ run に artifact `python-uv-ci-junit-test` があり、14 日残る設定か |
| testing.ci-test-evidence 3 | JUnit XML の test の数が 1 以上か |
| testing.ci-test-evidence 4 | skip の数が test の数より少ないか |
| testing.ci-test-evidence 5 | run の commit が、見る commit と同じか |
| quality.lint-format 4 | 部品が整形の検査を走らせるか (`ci.yml` の入力、書いていなければ pin の版の部品の既定)、記録の file、check `test` の成否を突き合わせる |

ほかの条件は「見ていない」と出します。合格には数えません。

証跡は、次のときだけ使います。どれかが欠けると、その証跡を使う条件を `pass` にしません。

- check `test` が終わっていて、その run が見る commit の `.github/workflows/ci.yml` から動いている。
- artifact が、その run の最新の回 (採った check の始まり以降、終わりの少し後まで) に作られている。やり直す前の回の
  artifact は使わない。
- 採用した版を決められる (部品の pin が 40 桁の SHA で、版の tag に当たる)。版の分からない部品は、入力の扱いも check の
  意味も分からないので、根拠にしない。
- check `test` の成否を、部品の結果とみなせる。部品が job `test` にあり、job の名前を替えておらず、部品の step と job に
  `if` も `continue-on-error` も無い。
- 一覧 (check、run、artifact、tag) を最後のページまで読め、数が `total_count` と合う。

quality.lint-format 4 は、次のように決めます。

- その版に条件 4 が無い: `unknown` (この版に無い条件)。
- 記録の file を読めないか、形が違う (見送りに戻す Issue が無い場合を含む): `error`。
- `format-check` が true か false でない (式を書いた場合を含む): `error`。部品の既定には戻しません。
- 記録の file に見送りがあり、整形の検査が走っていない: `unknown` (見送り。合格に数えない)。
- 記録の file に見送りがあるのに、整形の検査が走っている: `unknown` (食い違い)。
- 記録が無く、`ci.yml` で `format-check` を false にしている: `fail` (記録の無い見送り)。
- 記録が無く、pin の版の部品が既定で整形の検査を走らせない: `unknown` (まだ取り込んでいない)。
- 整形の検査が走っている: check `test` の成否で `pass` か `fail`。

答え (`.copier-answers.yml` の `format_check`) ではなく `ci.yml` を読むのは、v0.1.0 から移る途中に、`ci.yml` に写した見送りの
2 行はあるのに答えがまだ無い期間があるためです。答えと `ci.yml` が食い違うときは、注意として出します。

## 出すもの

条件ごとに、`pass` / `fail` / `unknown` / `error` と理由を出します。`unknown` は、見送り、この版に無い、まだ取り込んでいない、
見ていない、などで、どれも合格に数えません。`error` は、CI の結果や版を読めなかったときです。

exit code は、0 が fail と error の無いとき、1 が fail か error のあるとき、2 が使い方の誤りか、基になる情報を読めないときです。

## 守ること

- 結果 (評価) は端末に出すだけで、file に残しません。Issue、PR、commit のような public な所にも貼りません。評価には、守りの
  抜けが含まれうるためです。
- artifact は、一覧の大きさで先に上限を見ます。download は、受け取りながら上限で止めます。
- JUnit XML は、zip の中の `junit.xml` だけを、大きさの上限つきで expat で読みます。DOCTYPE か ENTITY の宣言があれば、
  文字の符号化に関わらず読みません。読むのは test、skip、失敗、error の数だけで、test の名前や message は出しません。
- この点検は、product が pin して使う部品ではありません。変えても engineering-catalog の版は上げません。

## test

```sh
uv run --no-project --with pyyaml==6.0.2 --with markdown-it-py==4.2.0 -- \
  python -I -B -m unittest discover -s checks/ci-evidence/tests -v
```

GitHub の API は作り物に替え、network を使いません。engineering-catalog の版は、一時の git の repo に tag を切って作ります。
