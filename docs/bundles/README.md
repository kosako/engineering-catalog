# 組み合わせ

1 つの stack (言語と、依存を入れる道具) で、[要求](../requirements/README.md) をどう満たすかを書く。要求は組み合わせの名前を
書かず、組み合わせだけが要求を指す。だから、stack を足しても替えても、条件は変わらない。

## 使える組み合わせ

| 組み合わせ | 選ぶとき |
| --- | --- |
| [python-uv](python-uv.md) | Python で、依存を uv で入れる |
| [node-npm](node-npm.md) | TypeScript か JavaScript で、依存を npm で入れる |

どちらの言語にするかは、[技術の表](../technologies/README.md#表) で決める。今ある repo は、選んだ文書の「当てはまる repo」に合うかを先に見る。
合わないときと、どちらの行にも当たらないときは、[stack がまだ無いとき](#stack-がまだ無いとき) へ進む。1 つの repo に 2 つの組み合わせを当てる形には、まだ対応していない。

組み合わせが決めるのは、言語、依存を入れる道具、CI の job の中身である。lint、整形、型、test の道具は、決めるか product に任せるかを、
各文書の頭の表に書く。DB、認証、動かす場所は決めない。決めると、DB を替えるたびに
組み合わせごと選び直すことになるためである。

## 組み合わせの約束

どの組み合わせも、次を守る。守っていれば、中身の道具は何でもよい。

1. 名前は `<言語か実行環境>-<依存を入れる道具>`。文書、部品 (`<名前>-ci`)、template、見本が同じ名前を使う。
2. 検査を見送る入力は `lint-check`、`format-check`、`type-check` の 3 つの名前だけを使い、要るものだけを持つ。値は `true` か `false`、既定は `true`。test は見送れない。
3. 部品は job `test` から呼ぶ。この名前が、必須の check の名前になる。
4. test の結果は JUnit XML で残す。走った test の数を、`actions/check_junit.py` が数えられる形にする。artifact の名前は `<部品の名前>-junit-<job の名前>`、期間は 14 日。失敗した run でも残す。
5. 検査が 1 つでも落ちれば、0 以外で終わる。走った test が 0 件でも、全部 skip でも落ちる。
6. 部品が版を決めるのは、依存を入れる道具だけ。lint、整形、型、test の道具の版は、product の lock が決める。言語の版は、product の file に 1 つだけ書く。lock と一緒に repo に置き、手元と CI が同じ file を読む。
7. 組み合わせの表と、下の表を合わせると、要求の条件が全部 1 回ずつ出る。
8. 見本の project を持ち、CI が template と部品を当てる。わざと壊した見本で、落ちることも見る。

python-uv の入力 `pytest-args` は、この約束より前に公開した例外である。走った test を数える step は、runner に `python3` (3.9 以上) があることを前提にする。

## stack に依らない満たし方

| 条件 | どう満たすか |
| --- | --- |
| [ci.hardened-workflow](../requirements/ci.hardened-workflow.md) の 1、2、4、5 | template の `ci.yml` が最初から満たす。書き足した job は review で見る |
| ci.hardened-workflow の 3 | template が SHA で pin し、更新の道具が版の comment ごと上げる。product の CI でも見るなら、[zizmor](https://docs.zizmor.sh/) などを足す |
| ci.hardened-workflow の 6 | template は GitHub の runner を使う |
| [deps.update-automation](../requirements/deps.update-automation.md) の 1、3、4 | template の `dependabot.yml`。道具は Dependabot |
| [testing.ci-test-evidence](../requirements/testing.ci-test-evidence.md) の 2 | 部品が JUnit XML を artifact に 14 日残す |
| testing.ci-test-evidence の 3、4 | 部品が、走った test の件数を見て落とす |
| testing.ci-test-evidence の 5 | GitHub の設定で、`main` の必須の check に `test` を足す。結果は commit ごとに付く。設定が使えない repo では、merge の前に、head の commit の結果を見る |

`ci.yml` は product の file である。template は最初の 1 回だけ置き、後の版では触らない。守りの直しが要る版では、release の説明に手で直すことを書く。

## 今ある CI の隣に置くとき

template の workflow は新しい file として足し、自分の workflow は書き換えない。自分の job が動く条件、待つ順番、必須の check は、そのまま残る。
置く command は、組み合わせの文書にある。文書の「`ci.yml`」は、以降、置いた file に読み替える。同じ名前の file が既にあれば、command は何も書かずに止まる。
その時は、使っていない名前に替える。

見るのは、次の 2 つの重なりだけである。

- `concurrency` の `group`。template は、workflow の `name:` と PR の番号で作る。自分の workflow の group が同じ値になりうるなら、足した方の
  `name:` を変える。重なると、片方の run がもう片方を取り消す。
- check の名前 `test`。自分の job の check も `test` なら、その job に、まだ使っていない `name:` (`own-test` など) を付ける。job の key は変えないので、`needs:` は切れない。
  `test` が必須の check だったなら、付けた名前も必須に加える。

部品を呼ぶ job には、`if:` も `needs:` も付けない。飛ばされた job は、[必須の check では成功になる](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)ため。

部品と重なる自分の job は、残しても時間が余計にかかるだけである。消すのは別の PR にし、それを待つ job、file を呼ぶ workflow、必須の check を先に見る。
自分の workflow が [ci.hardened-workflow](../requirements/ci.hardened-workflow.md) を満たすかも、そこで見る。

## 更新する

部品の pin は Dependabot が PR で上げる。`ci.yml` は product の file なので、template の更新では変わらない。

1. Dependabot が出した、部品の pin を上げる PR を merge する。先に release の説明の頭を読み、新しく落ちる場合があれば直す。
2. 別の branch で、template が置いたほかの file を同じ版に上げる。作業中の変更が無い状態で走らせる。
   `--vcs-ref` は、1 で merge した pin の行の終わりにある版にする。その版の tag でこの文書を読めば、下のままでよい。[記録の file を分けた repo](#別の-template-を使っている-repo) では、`--answers-file` も付ける。

   ```sh
   uvx --from copier==9.19.1 copier update --defaults --vcs-ref v0.4.1 &&
   git status --short
   ```

3. `UU` の file があれば競合している。Copier は競合しても exit 0 で終わるので、必ず見る。直して PR にする。

続けて、組み合わせの文書の「更新する」にある、その stack だけのことを行う。

## stack がまだ無いとき

Go や Swift のように言語が違うとき、pnpm や Poetry のように依存を入れる道具だけが違うとき、repo の形が組み合わせの「当てはまる repo」に合わないときは、次の 4 つから始める。
要求は、どれも先に「当てはまる repo」を見て、合うものだけを当てる。

1. stack に依らない要求 (`ci.hardened-workflow`、`deps.update-automation`) は、そのまま当てる。
2. `quality.` と `testing.` の要求は、上の約束の 2 から 5 に合わせて自分の `ci.yml` に書く。job の名前は `test`、結果は JUnit XML にする。
3. 満たせない条件は、[外すときの記録の置き場](../requirements/README.md#外すときの記録の置き場) に従って残す。守りの条件は repo に書かない。
4. product の `AGENTS.md` を、下の例の形で書く。

組み合わせができたら、job の中身を部品を呼ぶ 1 行に替える。名前と結果の形が同じなので、必須の check の設定は変わらない。

## 別の template を使っている repo

Copier は、当てた template の記録を `.copier-answers.yml` に持つ。別の template のものが既にある repo では、組み合わせの文書の手順は止まる。
そのまま当てると記録が置き換わり、前の template の更新ができなくなるためである。

記録の file を分ける。組み合わせの文書の `copier copy` と、後の `copier update` の両方に
`--answers-file .copier-answers.engineering-catalog.yml` を付け、`copier copy` の前の `test ! -e` の file も同じ名前に替える。

## product の AGENTS.md

AI agent への指示は、product の root の `AGENTS.md` を正本にする。`CLAUDE.md` には、それを読み込む `@AGENTS.md` の 1 行だけを書く。(見た 4)

- 書くのは、確かめる command 1 つ、正本の置き場、触らない file、変えたら一緒に直す file、設計を確かめる所。
- repo を読めば分かることと、機能の仕様は書かない。仕様を抱えた file は 830 行になり、code を変えるたびに直す所になった。(見た 1)
- 20 行を目安にする。(判断) 毎回全部が読まれ、[長いほど守られにくい](https://code.claude.com/docs/en/memory) ため。
- 例外を許さない決まりは、文でなく CI に置く。指示の file は [強制ではない](https://code.claude.com/docs/en/memory) ため。
- 確かめる command は CI と同じ検査にする。(判断) agent が通した変更が、CI で落ちるのを減らすため。
- まだ無い repo では、当てはまる行だけで作る。部品を入れる PR と上げる PR は、それを待たない。(判断) どちらも `AGENTS.md` が無くても動くため。

形の決まった欄は無い ([AGENTS.md](https://agents.md/))。例は次のとおりである。

```md
# <product の名前>

- 確かめる: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`
- 正本: 設計の決定は `docs/product.md`。DB の形は `migrations/`
- 触らない: `ruff-base.toml`、`.copier-answers.yml`
- 一緒に直す: 設定の項目を足したら `.env.example`
- 設計を決める前か変える前: https://github.com/kosako/engineering-catalog の README を開き、設計を確かめる page へ進んで、変えるものの行から読む
- engineering-catalog の版: `.github/workflows/` で部品 (`kosako/engineering-catalog/actions/`) を呼ぶ行の tag で読む。無ければ最新の tag。main は次の版の途中のことがある
```

## 組み合わせを足すとき

足すのは、同じ stack の product が 2 つ出てからにする。(判断) 1 つだけでは、stack の決まりか、その product の都合かを見分けられないためである。
