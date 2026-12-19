# python-uv (Python + uv)

- 層: stack ごとの組み合わせ
- 状態: v0.1.0 で入れた。既定で走る検査に、v0.2.0 で整形の検査を、v0.3.0 で型の検査を加えた

## 当てはまる repo

- Python の project で、依存を uv で管理している (`pyproject.toml` と `uv.lock`)。
- Python の版を `.python-version` で固定している。
- lint に ruff、test に pytest を使っている。型の検査には mypy を使う (まだ入れていない repo は、下の
  「型の検査を始める」で入れるか、見送る)。

## 部品

| 部品 | 置き場 | 中身 | 入る Issue |
| --- | --- | --- | --- |
| composite action `python-uv-ci` | `actions/python-uv-ci/` | uv を入れる、`uv sync --locked`、`ruff check`、`ruff format --check` と mypy (どちらも既定で走らせる。入力で外せる)、pytest、結果の JUnit XML を残す | #6、#61 |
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
| quality.lint-format の 4 | 部品が、既定で `uv run ruff format --check` を走らせる。見送るときは、template の質問 `format_check` の答えを false にする (下の「検査を見送る」) |
| [quality.type-check](../requirements/quality.type-check.md) の 1 | 部品が、既定で `uv run mypy` を走らせる。見送るときは、template の質問 `type_check` の答えを false にする (下の「検査を見送る」) |
| quality.type-check の 2 | mypy は repo の `uv.lock` の版で動く。部品は引数を渡さず、mypy が repo の `pyproject.toml` の `[tool.mypy]` を読む。手元の `uv run mypy` と同じ検査になる |
| quality.type-check の 3 | repo が `files` に本体の全部を書く。部品は `files` があるかだけを見る。全部を指しているかは review で見る (下の「型の検査を始める」) |
| quality.type-check の 4 | repo が `disallow_untyped_defs = true` を書く。部品が、全体でこの設定が抜けていれば CI を落とす。一部だけを緩めた所は review で見る |
| quality.type-check の 5 | repo が型の情報だけの package (stubs) を入れ、無い library だけを設定で外す。部品が、全体で外す設定があれば CI を落とす。library ごとの外し方は review で見る |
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

### 操作の列を道具に作らせる test

[testing.writing-tests](../guidelines/testing.writing-tests.md) の「操作の列を道具に作らせる test」にも、Hypothesis を
使います。操作の列を作る仕組み (`hypothesis.stateful` の `RuleBasedStateMachine`) が入っています。暫定です。使った
product は、まだ 1 つです。

- 依存と CI は、上の「入力を道具に作らせる test」と同じです。dev の依存に `hypothesis` があれば、加えるものは
  ありません。pytest が、ほかの test と一緒に走らせます。
- 操作は、machine の class のメソッドとして書きます。何も設定しなければ、最後まで通った列を最大 100 本まで試し、
  1 本の列は最大 50 段です。本数の上限は `max_examples` で、1 本の長さの上限は `stateful_step_count` で変えます。
  試す本数は上限より少ないことがあります。反例を縮めるときは、これとは別に列を試します。
- 何も設定しなければ、1 件ごとの時間の上限は無く、health check も止まっています。設定を変えるときは、machine の設定を
  土台にして作ります。例えば `Machine.TestCase.settings = settings(Machine.TestCase.settings, max_examples=200)`
  のように書きます。土台にせずに置き換えると、`default` の設定では 200 ミリ秒の上限が戻り、health check も効きます。
- `ci` の設定では、乱数の種を machine の class から決めます。上の小節と同じく、machine の class、入力の作り方、
  Hypothesis の版、Python の版のどれも変えず、test が通っている間は、毎回、同じ列が試されます。`--hypothesis-seed` を
  渡しても、列は変わりません。class に comment を足すだけの変更では、列は変わりませんでした。
- 上の「入力を道具に作らせる test」と同じく、test を書いたときと、操作や性質を変えたときに、`default` の設定で
  1 回走らせます。`ci` の設定で作る列に無い順は、何度走らせても試されないためです。
- 落ちた test は、反例の列を縮めるのに時間がかかることがあります。Hypothesis は、縮める処理を打ち切る目安を 300 秒に
  しています。
- Hypothesis は、1 本の列ごとに、使う操作 (rule) を選んで列を作ります。必要な操作がそろわない列もあり、rule が多いほど、
  そろう列は少なくなりがちです。指針の、作られにくい列の直し方のうち、似た操作を 1 つにまとめる形は、rule の数を
  減らすことに当たります。対象の数を減らす形と、値を選ばれやすくする形は、rule の数を変えずに使えます。
- ある操作を含んだ列の割合は、`event()` で目印を付け、`--hypothesis-show-statistics` で読めます。出る数字は、その目印を
  含んだ列の割合で、1 本の列に何回出たかは分かりません。回数を見るときは、test の中で自分で数えます。`event()` は
  test の中でしか呼べません。統計に出る `Retried draw ... to satisfy filter` は、条件に合わない候補を選び直したことを
  示します。列を捨てたことや、その原因が precondition だったことまでは分かりません。
- `default` の設定では、落ちた列が `.hypothesis/` に残り、次に走らせたときに先に試されます。直しを外して test が
  落ちることを見た後は、直しを戻した code で、まず残った列が通ることを見ます。新しく作る列だけで試したいときは、
  その run に限って `database=None` を指定するか、環境変数 `HYPOTHESIS_STORAGE_DIRECTORY` で保存先を分けます。

上の内容は、Hypothesis 6.170.27 と 6.170.33 の source を読み、小さな test を走らせて確かめたものです。

## 部品の入力

| 入力 | 既定 | 何を変えるか |
| --- | --- | --- |
| `format-check` | `true` (v0.1.0 は `false`) | `ruff format --check` を走らせるか |
| `type-check` | `true` (v0.2.0 までの部品には無い) | mypy と、その前の設定の確認を走らせるか |
| `pytest-args` | `-q` | pytest に渡す引数 |

uv の版は入力にせず、部品の中で固定します。全部の repo が同じ版の uv で動きます。

test の結果は `${{ runner.temp }}/python-uv-ci/junit.xml` に書き、artifact `python-uv-ci-junit-<job の名前>` として 14 日
残します。同じ job を matrix で並べると artifact の名前がぶつかるので、その使い方にはまだ対応していません。

## 部品の入力の変え方

template で置いた `ci.yml` では、部品の入力を Copier の質問の答えで変えます。部品の step に `with:` を手で足しません。
部品の pin の行は版ごとに変わるので、そのすぐ下に手で足した行は、`copier update` のたびに競合します (Copier 9.19.1 で
試した)。

| 質問 | 既定 | 答えで変わること |
| --- | --- | --- |
| `format_check` | `true` | false にすると、部品の step に `with:` と `format-check: "false"` を書き、整形の検査を見送る |
| `type_check` | `true` | false にすると、部品の step に `with:` と `type-check: "false"` を書き、型の検査を見送る |

`pytest-args` には、まだ質問がありません。変えたい repo が出たら、engineering-catalog に質問を足した版を出してから使います。

### 目印の行

template は、部品の step のまわりに、目印の comment の行 (`# ---- … ----`) を 3 つ置きます。この 3 行は、template を直す
ときも、文と位置を変えません (engineering-catalog の CI が確かめる)。

| 置く所 | 無いと困ること |
| --- | --- |
| 部品の pin の行のすぐ上と、すぐ下 | Dependabot が先に pin を上げた repo で、`copier update` が pin の行と競合する |
| 部品の step の最後 (`with:` があれば、その後) | すぐ下に自分の job を足した repo で、見送りの答えを変えるたびに `copier update` が競合する |

repo に固有の step と job は、3 つ目の目印の行より下に足します。3 つの行がそろっていれば、Dependabot が先に pin を上げて
いても、下に自分の job があっても、答えを変える `copier update` は競合しません (Copier 9.19.1 で試した)。

### 検査を見送る

整形の検査と型の検査は、すぐに通せない repo では見送れます。答えを false にして、新しい版を当てます。部品の pin も同じ版に
なるので、PR は 1 本で済みます。

```sh
uvx --from copier==9.19.1 copier update --defaults --vcs-ref <新しい版> --data type_check=false
```

- 整形の検査は `--data format_check=false` です。両方を見送るときは、`--data` を 2 つ並べます。
- 今の版のまま見送るときは、`--vcs-ref` に今の版を書きます。
- template をまだ当てていない repo では、最初に当てる `copier copy` に、同じ `--data` を付けます (下の「template の当て方と
  更新」)。
- Dependabot が出した新しい版の PR が、検査で落ちたときも同じです。その PR は merge せず、この PR を先に入れます。入れると、
  Dependabot の PR は要らなくなります。

同じ PR で、記録の file (`.github/engineering-catalog.yaml`) に例外を書きます。file の全体の形は、
[要求の README](../requirements/README.md#記録の-file-の形) にあります。

```yaml
  - requirement: quality.type-check
    condition: 1
    decision: defer
    reason: 今ある誤りを、何本かの PR に分けて直すため
    review_when: 2027-03-31
    issue: 123
```

整形の検査では、`requirement` を `quality.lint-format`、`condition` を `4` にします。

型の検査の見送りは、次の順で終えます。

1. 見送ったまま、mypy と設定を入れる PR を出す (下の「型の検査を始める」)。手元の `uv run mypy` で、誤りを見られるように
   なる。
2. 誤りを、何本かの PR に分けて直す。この間に入った新しい誤りは、CI では止まらない。
3. 誤りが 0 件になったら、答えを true にして当て (`--data type_check=true`)、記録の例外を消す。

整形の検査の見送りは、整形をそろえてから、答えを true にして当て (`--data format_check=true`)、記録の例外を消します。

## template の当て方と更新

template は、engineering-catalog の tag を指定して当てます。tag の無い commit から描くと、部品の pin の版の comment が
版の名前にならず、Dependabot の pin の検査を通りません。Copier の版は固定して使います。

```sh
# 最初に当てる (template から作っていない repo では、既にある file を上書きするので、差分を PR で見る)。版は、GitHub の
# release の一番新しいもの。検査を見送るときは、--data type_check=false か --data format_check=false を付ける
uvx --from copier==9.19.1 copier copy --vcs-ref <一番新しい版> --defaults --overwrite gh:kosako/engineering-catalog .

# 新しい版を当てる。版は、Dependabot が部品の pin を上げた版にする (ci.yml の pin の comment)
uvx --from copier==9.19.1 copier update --defaults --vcs-ref <Dependabot が上げた版>
```

- `copier update` では、Dependabot が上げた版を `--vcs-ref` で指します。指さないと、一番新しい tag まで上がります。
  cooldown で待っている版まで先に入り、部品の pin が Dependabot の版とずれます。
- repo で足した変更は残ります。競合した所には、git の競合の形 (`<<<<<<<`) が入ります。Copier は競合しても exit 0 で
  終わるので、当てた後に `git status --short` で `UU` の file が無いかを見て、あれば直してから PR にします。
- `ci.yml` が競合するのは、次のときです (Copier 9.19.1 で試した)。どれにも当たらない repo では、競合しませんでした。
  - 部品の step のすぐ下に自分の job がある repo に、3 つ目の目印の行を持つ版 (v0.3.0 以降) を初めて当てるとき。
    この 1 回だけです。template の行 (`after updating` の側) を上に、自分の job (`before updating` の側) を下に残します。
    逆にすると、見送りの `with:` が自分の job の末尾の step に付き、部品に届きません。
  - v0.1.0 で当てた repo で、Dependabot が上げた pin の PR を先に merge したとき。v0.1.0 では、pin の行の上下に目印の行が
    無いためです。template の側を採ります。
  - template が置いた行 (comment を含む) を書き換えてあり、新しい版でも同じ所が変わったとき。
- template は `--trust` なしで動きます。任意の command を走らせる機能 (Jinja の拡張、`_tasks`、`_migrations`) を使って
  いないためです。
- 既にある file がある repo に、`--overwrite` を付けずに当てると、Copier はぶつかりを知らせて何も書かずに止まります。
- template が置く `ci.yml` の部品の pin は、template の版と同じ commit を指します。Dependabot が先に pin を上げていても、
  同じ版の `copier update` の結果と同じ行になるので、ぶつかりません (Copier 9.19.1 で確かめた)。pin の行のすぐ隣の行が
  変わらないことが前提で、そのために目印の行を置いています (上の「目印の行」)。
- template の中の外部の action の pin (例: `actions/checkout`) は、Dependabot が上げません (template の file は `.jinja`
  で終わるため)。engineering-catalog の版を切るときに、手で上げます。そのときは、この repo の CI が照らす期待値
  (`scripts/check_rendered_python_uv.py`) も直します。product の側の pin は、product の Dependabot が上げます。
- template が置く `dependabot.yml` の既定は、`uv` が週 1 回、`github-actions` が月 1 回です。どちらも cooldown は 7 日です。
  間隔は repo ごとに変えてよいものとします。

## 最初に 1 回だけすること

`pyproject.toml` には、依存や build の設定など、product に固有の中身が多いので、template には持たせません。template を
当てるときに、ruff と mypy の設定を手で書きます。

### ruff の設定を書き換える

ruff の設定を、次の形に書き換えます。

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

### 型の検査を始める

型の検査は既定で走ります。mypy か設定が無いと CI が落ちるので、template を当てる PR で、次の 4 つをします。誤りが多くて
すぐに直せない repo は、先に見送ります (上の「検査を見送る」)。見送っている間は、mypy も設定も要りません。

1. `uv add --dev mypy` で、mypy を開発用の依存に入れる。CI は `uv.lock` の版で動く。
2. `pyproject.toml` に、次の設定を書く。

   ```toml
   # 型の検査 (engineering-catalog の要求 quality.type-check)
   [tool.mypy]
   files = ["src/example"]        # 本体の全部。配る package に書いた場所と同じにする
   disallow_untyped_defs = true   # 引数や戻り値の型の書き漏れを誤りにする
   ```

3. `uv run mypy` を走らせ、型の情報が無い library の誤り (`import-untyped`) を先に片付ける。
   - mypy が `Hint:` で package の名前を出したら、それを `uv add --dev` で入れる。
   - 名前が出ないときも、PyPI で `types-<library の名前>` と `<library の名前>-stubs` を探す。mypy が案内しないものもある。
     入れる前に、どの project が配っているかを見る。
   - どちらも無いときだけ、library ごとに外し、理由を comment に書く。

     ```toml
     [[tool.mypy.overrides]]
     # example_lib は型の情報を持たず、stubs も無い
     module = ["example_lib", "example_lib.*"]
     ignore_missing_imports = true
     ```

4. 残った誤りを直す。

部品は、mypy の前に `pyproject.toml` の全体の設定を見て、次のどれかに当たれば、理由を出して CI を落とします。

- mypy が `uv.lock` に無い。
- `[tool.mypy]` に `files` が無い。
- `disallow_untyped_defs` が true でない (`strict = true` でもよい)。
- 型の情報が無い library の誤りを、全体で消している (`ignore_missing_imports`、`follow_untyped_imports` など)。
- 型の書き漏れの誤り (`no-untyped-def`) か、誤りの全部 (`ignore_errors`) を、全体で消している。
- `mypy.ini` か `.mypy.ini` がある。mypy が、`pyproject.toml` の設定を読まなくなるため。

次の 3 つは CI で止まらないので、review で見ます。

- `files` が、本体の全部を指しているか。`exclude` で本体の file を外していないか。
- 本体の module を緩める `[[tool.mypy.overrides]]` が無いか。緩めるときは、記録の file に条件 3 か 4 の例外を書く。
- file の中に、検査を緩める `# mypy:` の行が無いか。

mypy の動きは、2.4.1 で試しました。

## 決まりやすい構造

この組み合わせを選ぶと、部品と template の作りから、次のことが決まりやすくなります。技術ごとの傾向は、
[Python](../technologies/python.md) と [pytest](../technologies/pytest.md) の項目にあります。

- repo の root が、1 つの Python の project になる。部品が、root で依存を入れ、ruff、mypy、pytest を走らせるため。
  1 つの repo に複数の project を置く形は、試していない。
- 確かめる Python の版は、`.python-version` の 1 つになる。複数の版で走らせる形 (matrix) には、まだ対応していない。
- lint、整形の検査、型の検査、test が、1 つの job の中で順に走る。整形の検査と型の検査は既定で走り、見送ることもできる。
  前の検査が落ちると、後の検査は走らない。test の全部が、1 回の pytest で、job の時間の上限
  (template の既定は 15 分) に収まる前提になる。
- template が置く job は、DB の server のような service を持たない。service が要る test は、そのままでは走らない。
- ruff、mypy、pytest は、product の依存に入り、`uv.lock` の版で動く。
- 型の検査は、product の Python の環境で動く。型の情報を持つ library の版を上げる変更でも、型の誤りで CI が落ちうる。
- 部品が見るのは、lint、型の検査、test まで。build、配布、deploy は持たないので、product ごとに決める。
