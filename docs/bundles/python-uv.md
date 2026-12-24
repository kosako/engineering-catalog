# python-uv (Python + uv)

Python の product で、[要求](../requirements/README.md) を満たす CI と設定を置く手順である。どの組み合わせにも共通の約束と、stack に
依らない満たし方は、[組み合わせの README](README.md) にある。

| この組み合わせが決めること | product が選ぶこと |
| --- | --- |
| Python、uv、ruff、mypy、pytest、CI の job `test` の中身 | DB、認証、LLM、動かす場所、build、配布、framework |

## 当てはまる repo

- root に Python の project が 1 つある。1 つの repo に複数の project を置く形には、まだ対応していない。
- 依存を uv で管理する (`pyproject.toml` と `uv.lock`)。Python の版は `.python-version` に 1 つだけ書く。
- CI を GitHub Actions で動かす。
- 部品の CI で確かめている Python は 3.12 だけ。ほかの版では、最初の PR で通ることを見る。

## 始める

空の directory から始める。1 行目の `demo-app` を product の名前 (小文字と `-`) に替えて、全部を貼る。

```sh
name=demo-app && module=$(printf %s "$name" | tr - _) &&
uv init --package --python 3.12 "$name" && cd "$name" &&
uvx --from copier==9.19.1 copier copy --vcs-ref v0.4.1 --defaults --data template=python-uv gh:kosako/engineering-catalog . &&
uv add --dev ruff mypy pytest &&
cat >> pyproject.toml <<TOML &&

[tool.ruff]
extend = "ruff-base.toml"

[tool.mypy]
files = ["src/$module"]
disallow_untyped_defs = true
TOML
mkdir -p tests && cat > tests/test_main.py <<PY &&
import pytest

from $module import main


def test_main_prints_a_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    assert "$name" in capsys.readouterr().out
PY
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

最後の行が、CI と同じ検査である。通ったら次の順に進める。

1. product の `AGENTS.md` を書く ([例](README.md#product-の-agentsmd))。
2. 全部を commit し、既定の branch を `main` にして GitHub に push する。`uv.lock` と `.copier-answers.yml` も commit に入れる。
3. branch を切って PR を 1 本出す。check `test` が緑になったら、GitHub の設定で `main` の必須の check に `test` を足す。

## 今ある product に当てる

先に誤りの数を数え、直すか見送るかを決めてから PR にする。作業中の変更が無い状態で始める。

### 1. template と道具を入れる

```sh
test ! -e .copier-answers.yml && git switch -c adopt-engineering-catalog &&
uvx --from copier==9.19.1 copier copy --vcs-ref v0.4.1 --defaults --overwrite --data template=python-uv gh:kosako/engineering-catalog . &&
uv add --dev ruff mypy pytest &&
git status --short && git diff -- .github
```

- `.copier-answers.yml` が既にあれば、何もせずに止まる。[別の template を使っている repo](README.md#別の-template-を使っている-repo) の形に替える。
- `ci.yml` が既にあれば、template は書き換えない。無ければ置く。
- `dependabot.yml` は置き換わる。自分で足していた設定は、差分を見て戻す。
- 更新の bot がほかに動いていないかを、設定の file と最近の PR で見る。動いていれば、どちらか 1 つにする。

### 2. 自分の CI の隣に置く

自分の `ci.yml` があって、template の `ci.yml` が置かれなかった repo だけの手順である。別の名前の file として足す。

```sh
test ! -e .github/workflows/engineering-catalog.yml && d=$(mktemp -d) &&
uvx --from copier==9.19.1 copier copy --quiet --vcs-ref v0.4.1 --defaults --data template=python-uv gh:kosako/engineering-catalog "$d" &&
sed 's/^name: CI$/name: engineering-catalog/' "$d/.github/workflows/ci.yml" > .github/workflows/engineering-catalog.yml
```

この文書の「`ci.yml`」は、以降この file に読み替える。同じ名前の file が既にあれば、何も書かずに止まる。その時は、使っていない名前に替える。

自分の workflow がある repo では、最後に [2 つの重なり](README.md#今ある-ci-の隣に置くとき)を見る。

### 3. 設定を書く

`pyproject.toml` の設定を、次の形にする。`files` は本体の場所に替える。mypy の説明は「[型の検査を始める](#型の検査を始める)」にある。

```toml
[tool.ruff]
extend = "ruff-base.toml"

[tool.mypy]
files = ["src/demo_app"]
disallow_untyped_defs = true
```

- 共通の規則と同じ設定 (`select`、`line-length` など) は消す。調整は、`extend-select` のように `extend-` で始まる設定で足す。
  `select` や `per-file-ignores` をそのまま書くと、共通の規則が置き換わる。
- `ruff.toml` か `.ruff.toml` があれば、中身を `pyproject.toml` に移して消す。あると、ruff が `pyproject.toml` の設定を読まないため。
- 部品は、`extend` が `ruff-base.toml` を指していないときと、この 2 つの file があるときに、CI を落とす。下の directory に置いた ruff の設定は見ない。
  その下では共通の規則が効かないので、review で見る。

### 4. 数えて、直すか見送るかを決める

CI は最初の失敗で止まり、後ろの検査の誤りが見えない。手元で、4 つとも止めずに走らせる。

```sh
uv run ruff check --statistics . ; uv run ruff format --check . | tail -n 1 ; uv run mypy | tail -n 1 ; uv run pytest -q | tail -n 3
```

| 検査 | すぐに直せないとき |
| --- | --- |
| 整形 | `uv run ruff format .` で一度にそろえる。ほかの作業とぶつかるなら [見送る](#検査を見送る) |
| lint | 整形をそろえた後に `uv run ruff check --add-noqa .` で、今ある誤りにだけ `noqa` を付ける。新しい code には規則が効く。`noqa` は減らすだけにし、減らす Issue を立てる |
| 型 | 誤りが一部の module にまとまっていれば、`[[tool.mypy.overrides]]` の `ignore_errors = true` でそこだけ外し、記録の file に `quality.type-check` の `3` を書く。全体に散っていれば [見送る](#検査を見送る) |
| test | 見送れない。落ちる test を先に直す |

### 5. PR を出す

product の `AGENTS.md` に、[例](README.md#product-の-agentsmd) のうち足りない行を足す。設計を確かめる 2 行は、そのまま写す。
PR の check `test` が緑になったら、GitHub の設定で `main` の必須の check に `test` を足す。これで終わりである。

## 要求をどう満たすか

ここに無い条件は、どの組み合わせでも同じ満たし方をする ([stack に依らない満たし方](README.md#stack-に依らない満たし方))。

| 条件 | どう満たすか |
| --- | --- |
| [deps.update-automation](../requirements/deps.update-automation.md) の 2 | template の `dependabot.yml` が、`uv` と `github-actions` を見る |
| [quality.lint-format](../requirements/quality.lint-format.md) の 1、4 | 部品が `ruff check` と `ruff format --check` を走らせる |
| quality.lint-format の 2 | ruff の版は `uv.lock`、設定は `pyproject.toml` が決める。手元の `uv run ruff check` と同じ検査になる |
| quality.lint-format の 3 | `ruff-base.toml` を `extend` で読む。部品が、読む設定になっているかを見る |
| [quality.type-check](../requirements/quality.type-check.md) の 1、2 | 部品が `mypy` を走らせる。版は `uv.lock`、設定は `pyproject.toml` が決める |
| quality.type-check の 3、4、5 | 部品が mypy の全体の設定を見る。設定で見えない所は review で見る ([型の検査を始める](#型の検査を始める)) |
| [testing.ci-test-evidence](../requirements/testing.ci-test-evidence.md) の 1 | 部品が `pytest` を走らせる |

## 部品の入力

| 入力 | 既定 | 何を変えるか |
| --- | --- | --- |
| `format-check` | `true` | `ruff format --check` を走らせるか |
| `type-check` | `true` | mypy と、その設定の確認を走らせるか |
| `pytest-args` | `-q` | pytest に渡す引数。前の版との互換のために残してある。新しく使わず、`pyproject.toml` の `addopts` に書く |

- uv の版は部品の中で固定する。ruff、mypy、pytest の版は、product の `uv.lock` が決める。
- test の結果は、artifact `python-uv-ci-junit-<job の名前>` に 14 日残る。同じ job を matrix で並べると名前がぶつかるので、その形には対応していない。
- job の時間の上限は、template では 15 分。普段の時間の 2 倍ほどになるように、product の `ci.yml` で変えてよい。

## 検査を見送る

整形と型の検査は見送れる。`ci.yml` の、部品を呼ぶ step の値を `"false"` にする。`with:` が無ければ足す。

```yaml
        with:
          type-check: "false"
```

同じ PR で、product の `.github/engineering-catalog.yaml` に例外を書く。形は [要求の README](../requirements/README.md#記録の-file-の形) にある。
型なら `requirement` を `quality.type-check`、`condition` を `1` に、整形なら `quality.lint-format` と `4` にする。

見送ったまま道具と設定を入れ、手元で誤りを見ながら、何本かの PR に分けて直す。この間に入った新しい誤りは、CI では止まらない。
0 件になったら値を `"true"` に戻し、同じ PR で例外を消す。

## 型の検査を始める

型の検査は既定で走る。mypy か設定が無いと、CI が落ちる。始めるときは次の順に進める。

1. `uv add --dev mypy` で mypy を入れ、`pyproject.toml` に次の設定を書く。

   ```toml
   [tool.mypy]
   files = ["src/demo_app"]       # 本体の全部。配る package に書いた場所と同じにする
   disallow_untyped_defs = true   # 引数や戻り値の型の書き漏れを誤りにする
   ```

2. `uv run mypy` を走らせ、型の情報が無い library の誤り (`import-untyped`) を先に片付ける。
   - mypy が `Hint:` で package の名前を出したら、`uv add --dev` で入れる。
   - 名前が出なければ、PyPI で `types-<library の名前>` と `<library の名前>-stubs` を探す。入れる前に、どの project が配っているかを見る。
   - どちらも無いときだけ、library ごとに外し、理由を comment に書く。

     ```toml
     [[tool.mypy.overrides]]
     # example_lib は型の情報を持たず、stubs も無い
     module = ["example_lib", "example_lib.*"]
     ignore_missing_imports = true
     ```

3. 残った誤りを直す。すぐに直せなければ、[数えて決める表](#4-数えて直すか見送るかを決める)の「型」のとおりにする。

部品は mypy の前に全体の設定を見て、次のどれかに当たれば CI を落とす。

- mypy が `uv.lock` に無い。`[tool.mypy]` に `files` が無い。`disallow_untyped_defs` が true でない (`strict = true` でもよい)。
- 型の情報が無い library の誤り、型の書き漏れの誤り、誤りの全部のどれかを、全体で消している。
- `mypy.ini` か `.mypy.ini` がある。mypy が `pyproject.toml` の設定を読まなくなるため。

型の情報を持つ library の版を上げるだけで、型の誤りで CI が落ちることがある。更新の PR の中で直す。

次の 3 つは CI で止まらないので、review で見る。

- `files` が本体の全部を指しているか。`exclude` で本体の file を外していないか。
- 本体の module を緩める `[[tool.mypy.overrides]]` が無いか。緩めるなら、記録の file に条件 3 か 4 の例外を書く。
- file の全体を緩める `# mypy: <設定>` の行が無いか。1 行だけの `# type: ignore[...]` と `# mypy: ignore[...]` (mypy 2.5 から) は数えない。

## 更新する

部品の pin は Dependabot が PR で上げる。`ci.yml` は product の file なので、template の更新では変わらない。

1. Dependabot が出した、部品の pin を上げる PR を merge する。先に release の説明の頭を読み、新しく落ちる場合があれば直す。
2. 別の branch で、ほかの file (`ruff-base.toml`、`dependabot.yml`) を同じ版に上げる。作業中の変更が無い状態で走らせる。
   `--vcs-ref` は、1 で merge した pin の行の終わりにある版にする。その版の tag でこの文書を読めば、下のままでよい。[記録の file を分けた repo](README.md#別の-template-を使っている-repo) では、`--answers-file` も付ける。

   ```sh
   uvx --from copier==9.19.1 copier update --defaults --vcs-ref v0.4.1 &&
   git status --short
   ```

3. `UU` の file があれば競合している。Copier は競合しても exit 0 で終わるので、必ず見る。直して PR にする。
4. product の `AGENTS.md` に設計を確かめる 2 行が無ければ、[例](README.md#product-の-agentsmd) から写す。
5. 自分で足した job に、部品と揃えた uv の版を書いているなら、一緒に上げる。Dependabot は、この版を上げない。部品が使う版は、上げた先の tag の [action.yml](../../actions/python-uv-ci/action.yml) にある。
6. v0.3.1 かそれより前の版から上げたときは、`ci.yml` を template が書くという古い説明を消す。今は product が直接変える。
   - `ci.yml` の comment。file の頭の説明、部品の step の上の説明、`# ----` で始まる行である。
   - README や設計の文書にある、同じ説明。

`ruff-base.toml` は直さない。`dependabot.yml` の間隔は product で変えてよく、同じ行が新しい版でも変わったときだけ競合する。

## 入力を道具に作らせる test

いつ書くか、何を確かめるかは [testing.writing-tests](../guidelines/testing.writing-tests.md) にある。Python では Hypothesis を使う。
template は入れないので、product が `uv add --dev 'hypothesis>=6.177'` で入れ、`.gitignore` に `.hypothesis/` を足す。

pytest がほかの test と一緒に走らせるので、CI は変えない。Hypothesis は 2 つの設定を自動で選ぶ。CI の中と判定したとき
(環境変数 `CI` や `GITHUB_ACTIONS` があるときなど) は `ci`、それ以外は `default` である。AI の session の shell にも `CI` が付いていることがある。

| | `ci` | `default` |
| --- | --- | --- |
| 作る入力 | 毎回同じ。関係の無い変更の CI が、新しい反例で落ちない | 走らせるたびに変わる |
| 1 件の時間の上限 | なし | 200 ミリ秒 |
| 落ちた入力 | 残さない | `.hypothesis/` に残し、次に先に試す |

- 性質の test では `deadline=None` を付ける。機械が混んでいるだけで落ちるのを防ぐため。
- test を書いたときと、入力の作り方を変えたときに、`uv run pytest --hypothesis-profile=default` で 1 回走らせる。`ci` は同じ入力しか試さないため。

操作の列は、`hypothesis.stateful` の `RuleBasedStateMachine` で作る。設定を変えるときは、
`settings(Machine.TestCase.settings, max_examples=200)` のように、machine の設定を土台にする。土台にしないと、`default` では 1 件
200 ミリ秒の上限が戻る。見たい操作が列に入っているかは、`event()` で目印を付け、`--hypothesis-show-statistics` で読む。
