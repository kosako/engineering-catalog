# python-uv (Python + uv)

- 層: stack ごとの組み合わせ
- 状態: v0.1.0 で入れ、v0.2.0 で整形の検査を既定で走らせるようにした

## 当てはまる repo

- Python の project で、依存を uv で管理している (`pyproject.toml` と `uv.lock`)。
- Python の版を `.python-version` で固定している。
- lint に ruff、test に pytest を使っている。

## 部品

| 部品 | 置き場 | 中身 | 入る Issue |
| --- | --- | --- | --- |
| composite action `python-uv-ci` | `actions/python-uv-ci/` | uv を入れる、`uv sync --locked`、`ruff check`、`ruff format --check` (既定で走らせる。入力で外せる)、pytest、結果の JUnit XML を残す | #6 |
| Copier の template `python-uv` | `templates/python-uv/` | 呼ぶ側の `ci.yml` (job の枠と checkout、部品を呼ぶ step)、`dependabot.yml`、ruff の共通の規則 `ruff-base.toml` | #7 |

product の repo では、部品は `ci.yml` の step から 40 桁の SHA で pin して呼びます。更新は Dependabot が届けます。
template で置いた file の更新は、agent が `copier update` を走らせて PR にします。

## 要求をどう満たすか

| 要求の条件 | 満たし方 |
| --- | --- |
| [ci.hardened-workflow](../requirements/ci.hardened-workflow.md) の 1、2、4 | template の `ci.yml` が、権限を `contents: read` にし、checkout で credential を残さず、`timeout-minutes` を持つ |
| ci.hardened-workflow の 5 | template の `ci.yml` が、`concurrency` の `group` を PR ごとに分け (PR の番号を使う)、`cancel-in-progress: true` を持つ。同じ PR に新しい push が来ると、古い run が取り消される。main への push は run ごとに別の group にし、取り消さない |
| ci.hardened-workflow の 3 | template と部品の中の外部の action を、SHA で pin する |
| [deps.update-automation](../requirements/deps.update-automation.md) の 2〜4 | template の `dependabot.yml` が、`github-actions` と `uv` を見て、cooldown と groups を持つ |
| [quality.lint-format](../requirements/quality.lint-format.md) の 1、2 | 部品が `uv run ruff check` を走らせる。ruff は repo の `uv.lock` の版で動くので、手元と CI で同じ版になる |
| quality.lint-format の 3 | template が `ruff-base.toml` を置き、repo の `pyproject.toml` が `extend` で読む (下の「最初に 1 回だけすること」) |
| quality.lint-format の 4 | 部品が、既定で `uv run ruff format --check` を走らせる。見送るときは、template の質問 `format_check` の答えを false にする (下の「部品の入力の変え方」) |
| [testing.ci-test-evidence](../requirements/testing.ci-test-evidence.md) の 1、2 | 部品が `uv run pytest` を走らせ、結果を JUnit XML で artifact に残す (14 日、失敗した run でも) |
| testing.ci-test-evidence の 3 | pytest は、test が 0 件だと終了 code 5 で失敗する (pytest 9.2.0 で確かめた)。CI が落ちる |
| testing.ci-test-evidence の 4 | pytest は、全部 skip でも成功で終わる (同じく確かめた)。点検 (`checks/ci-evidence/`) が JUnit XML を読んで見る |

## 指針の道具

[指針](../guidelines/) の書き方に使う道具は、ここに書きます。部品と template は、ここの道具を入れません。
使う product が、自分の repo に入れます。

### 入力を道具に作らせる test

[testing.writing-tests](../guidelines/testing.writing-tests.md) の「入力を道具に作らせる test」には、Hypothesis を
使います。暫定です。使った product は、まだ 1 つです。

- pytest が、ほかの test と一緒に走らせます。CI の workflow は変えません。
- 入れ方は 2 つです。dev の依存に `hypothesis` を加えます。Hypothesis が落ちた入力を記録する置き場 `.hypothesis/` を、
  git の対象から外します。
- 別の道具を選ぶときは、[何を項目にするか](../technologies/README.md#何を項目にするか) の問いを当てます。
  置き換えで済むなら、記録しません。作り直しになるときと、迷うときは、
  [選定の記録](../technologies/README.md#選定の記録の形) を書きます。

Hypothesis には、組み込みの設定が 2 つあります。`ci` と `default` です。CI の中だと判定したときは `ci` が、
そうでないときは `default` が、自動で選ばれます。下の表と、設定の選ばれ方は、Hypothesis 6.170.27 の source を
読んだ内容です。古い版には、この自動の切り替えが無いものがあります。

| 設定 | `ci` | `default` |
| --- | --- | --- |
| 道具が作る入力 | 乱数の種を、test の関数から決めて固定する | 乱数で作る。走らせるたびに変わりうる |
| 1 件ごとの時間の上限 | なし | 200 ミリ秒。超えると test が落ちる |
| 落ちた入力の記録 | 残さない | `.hypothesis/` に残し、次に走らせたときに読み直す |
| 1 本で作る入力の件数の上限 | 100 件 | 100 件 |

- `ci` が選ばれるのは、環境変数 `CI` があるときです。値が空でも、ある扱いになります。CI の service が付けるほかの
  環境変数でも、選ばれることがあります。GitHub Actions は、`CI` を自動で付けます。AI の session の shell にも、
  付いていることがあります。
- `ci` で乱数の種を固定するのは、道具の既定です。関係の無い変更の CI が、新しい反例で落ちないようにするためです。
  Hypothesis や Python の版を上げる変更では、作られる入力が変わりうるので、その CI で新しい反例が出ることがあります。
- 性質の test では、1 件ごとの時間の上限を外します (`deadline=None`)。`default` の設定で、機械が混んでいても落ちない
  ようにするためです。
- 1 本で作る入力の件数の上限は、道具の既定のままにします。作られる件数は、上限より少ないことがあります。
- `ci` の設定では、test の関数、入力の作り方、Hypothesis の版、Python の版のどれも変えず、test が通っている間は、
  毎回、同じ入力の組が試されます。test する code を変えて反例が出たときは、道具が、反例を小さくするために別の入力も
  試します。`default` の設定では、走らせるたびに、新しい入力が試されえます。
- 性質の test を書いたときと、入力の作り方を変えたときに、`default` の設定で 1 回走らせます。`ci` が選ばれる所では、
  `pytest --hypothesis-profile=default` で選べます。

## 部品の入力

| 入力 | 既定 | 何を変えるか |
| --- | --- | --- |
| `format-check` | `true` (v0.1.0 は `false`) | `ruff format --check` を走らせるか |
| `pytest-args` | `-q` | pytest に渡す引数 |

uv の版は入力にせず、部品の中で固定します。全部の repo が同じ版の uv で動きます。

test の結果は `${{ runner.temp }}/python-uv-ci/junit.xml` に書き、artifact `python-uv-ci-junit-<job の名前>` として 14 日
残します。同じ job を matrix で並べると artifact の名前がぶつかるので、その使い方にはまだ対応していません。

## 部品の入力の変え方

template で置いた `ci.yml` では、部品の入力を Copier の質問の答えで変えます。部品の step に `with:` を手で足しません。
部品の pin の行は版ごとに変わるので、そのすぐ下に手で足した行は、`copier update` のたびに競合します (Copier 9.19.1 で
確かめた)。

template は、pin の行のすぐ上と下に、印の comment の行 (`# ---- … ----`) を置きます。この 2 行は版をまたいで変えません。
pin の行のすぐ隣の行が変わると、Dependabot が先に pin を上げた repo で、`copier update` が pin の行と競合するためです。
印の行があるので、Dependabot が先に pin を上げていても、答えを変える `copier update` は競合しません (同じく確かめた)。
template を直すときも、この 2 行は変えません (engineering-catalog の CI が確かめる)。

| 質問 | 既定 | 答えで変わること |
| --- | --- | --- |
| `format_check` | `true` | false にすると、部品の step に `with: format-check: "false"` を書き、整形の検査を見送る |

`pytest-args` には、まだ質問がありません。変えたい repo が出たら、engineering-catalog に質問を足した版を出してから使います。

### 整形の検査を見送る

整形がすぐにそろえられない repo は、答えを false にして当て、外す理由と見直す時期を記録します
([要求の README](../requirements/README.md#外すときの記録の置き場))。

```sh
uvx --from copier==9.19.1 copier update --defaults --vcs-ref <今の版> --data format_check=false
```

質問の無い版 (v0.1.0) で当てた repo は、新しい版を取り込む前に見送りを入れることがあります。たとえば、Dependabot が
新しい版の PR を出し、整形の検査で CI が落ちたときです。そのときは、新しい版を答え false で当てた出力から、部品の step のまわり
(上の comment から `with:` の 2 行まで) を写した PR を先に入れます。pin の行だけは、今の行のままにします。1 文字でも
違うと、後の `copier update` で競合します。写した後の `copier update` では、答えを false にして当てます。

v0.1.0 で当てた repo は、見送らない場合も、v0.2.0 への `copier update` で 1 回だけ競合します。v0.2.0 で、pin の行の
すぐ隣に印の行が入るためです。template の側 (`after updating` の側) を採って直します。

```sh
# 写す元を、repo の外の空の directory に描く
uvx --from copier==9.19.1 copier copy --vcs-ref <新しい版> --defaults --data format_check=false gh:kosako/engineering-catalog <空の directory>
```

見送りを外すときは、整形をそろえてから、答えを true にして当てます (`--data format_check=true`)。`with:` の 2 行が
消えます。

## template の当て方と更新

template は、engineering-catalog の tag を指定して当てます。tag の無い commit から描くと、部品の pin の版の comment が
版の名前にならず、Dependabot の pin の検査を通りません。Copier の版は固定して使います。

```sh
# 最初に当てる (template から作っていない repo では、既にある file を上書きするので、差分を PR で見る)
uvx --from copier==9.19.1 copier copy --vcs-ref v0.2.0 --defaults --overwrite gh:kosako/engineering-catalog .

# 新しい版を当てる。版は、Dependabot が部品の pin を上げた版にする (ci.yml の pin の comment)
uvx --from copier==9.19.1 copier update --defaults --vcs-ref <Dependabot が上げた版>
```

- `copier update` では、Dependabot が上げた版を `--vcs-ref` で指します。指さないと、一番新しい tag まで上がります。
  cooldown で待っている版まで先に入り、部品の pin が Dependabot の版とずれます。
- repo で足した変更は残ります。ぶつかった所には印 (`<<<<<<<`) が入ります。Copier はぶつかっても exit 0 で終わるので、
  当てた後に `git status --short` で `UU` の file が無いかを確かめ、あれば直してから PR にします。

- template は `--trust` なしで動きます。任意の command を走らせる機能 (Jinja の拡張、`_tasks`、`_migrations`) を使って
  いないためです。
- 既にある file がある repo に、`--overwrite` を付けずに当てると、Copier はぶつかりを知らせて何も書かずに止まります。
- template が置く `ci.yml` の部品の pin は、template の版と同じ commit を指します。Dependabot が先に pin を上げていても、
  同じ版の `copier update` の結果と同じ行になるので、ぶつかりません (Copier 9.19.1 で確かめた)。pin の行のすぐ隣の行が
  変わらないことが前提で、そのために印の行を置いています (上の「部品の入力の変え方」)。
- template の中の外部の action の pin (例: `actions/checkout`) は、Dependabot が上げません (template の file は `.jinja`
  で終わるため)。engineering-catalog の版を切るときに、手で上げます。そのときは、この repo の CI が照らす期待値
  (`scripts/check_rendered_python_uv.py`) も直します。product の側の pin は、product の Dependabot が上げます。
- template が置く `dependabot.yml` の既定は、`uv` が週 1 回、`github-actions` が月 1 回です。どちらも cooldown は 7 日です。
  間隔は repo ごとに変えてよいものとします。

## 最初に 1 回だけすること

`pyproject.toml` には、依存や build の設定など、product に固有の中身が多いので、template には持たせません。最初に
template を当てるとき、ruff の設定を次の形に書き換えます。

```toml
[tool.ruff]
extend = "ruff-base.toml"

[tool.ruff.lint.extend-per-file-ignores]
# repo の事情で外す file と規則だけを書く
```

- 共通の file と同じ規則 (`select` など) は、`pyproject.toml` から消します。
- repo の調整は、`extend-select` や `extend-per-file-ignores` のように、`extend-` で始まる設定で足します。共通の規則に
  足されます。
- `select` や `per-file-ignores` をそのまま書くと、共通の規則が置き換わり、共通の分が消えます。これは共通の規則を
  外す判断になるので、記録します。
- Python の版 (`target-version`) は、共通の file に書きません。ruff が `pyproject.toml` の `requires-python` から推します。

この重なり方は、ruff 0.17.6 で確かめました。

## 決まりやすい構造

この組み合わせを選ぶと、部品と template の作りから、次のことが決まりやすくなります。技術ごとの傾向は、
[Python](../technologies/python.md) と [pytest](../technologies/pytest.md) の項目にあります。

- repo の root が、1 つの Python の project になる。部品が、root で依存を入れ、ruff と pytest を走らせるため。
  1 つの repo に複数の project を置く形は、試していない。
- 確かめる Python の版は、`.python-version` の 1 つになる。複数の版で走らせる形 (matrix) には、まだ対応していない。
- lint、整形の検査、test が、1 つの job の中で順に走る。整形の検査は既定で走り、見送ることもできる。
  前の検査が落ちると、後の検査は走らない。test の全部が、1 回の pytest で、job の時間の上限
  (template の既定は 15 分) に収まる前提になる。
- template が置く job は、DB の server のような service を持たない。service が要る test は、そのままでは走らない。
- ruff と pytest は、product の依存に入り、`uv.lock` の版で動く。
- 型の検査は走らない。部品に step が無いので、型の注釈は、product が道具を足さない限り確かめられない。
- 部品が見るのは、lint と test まで。build、配布、deploy は持たないので、product ごとに決める。
