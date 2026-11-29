# python-uv (Python + uv)

- 層: stack ごとの組み合わせ
- 状態: v0.1.0 で入れる

## 当てはまる repo

- Python の project で、依存を uv で管理している (`pyproject.toml` と `uv.lock`)。
- Python の版を `.python-version` で固定している。
- lint に ruff、test に pytest を使っている。

## 部品

| 部品 | 置き場 | 中身 | 入る Issue |
| --- | --- | --- | --- |
| composite action `python-uv-ci` | `actions/python-uv-ci/` | uv を入れる、`uv sync --locked`、`ruff check`、`ruff format --check` (入力で選ぶ)、pytest、結果の JUnit XML を残す | #6 |
| Copier の template `python-uv` | `templates/python-uv/` | 呼ぶ側の `ci.yml` (job の枠と checkout、部品を呼ぶ 1 行)、`dependabot.yml`、ruff の共通の規則 `ruff-base.toml` | #7 |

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
| [testing.ci-test-evidence](../requirements/testing.ci-test-evidence.md) の 1、2 | 部品が `uv run pytest` を走らせ、結果を JUnit XML で artifact に残す (14 日、失敗した run でも) |
| testing.ci-test-evidence の 3 | pytest は、test が 0 件だと終了 code 5 で失敗する (pytest 9.2.0 で確かめた)。CI が落ちる |
| testing.ci-test-evidence の 4 | pytest は、全部 skip でも成功で終わる (同じく確かめた)。後で作る点検が JUnit XML を読んで見る |

## 部品の入力

| 入力 | 既定 | 何を変えるか |
| --- | --- | --- |
| `format-check` | `false` | `ruff format --check` を走らせるか |
| `pytest-args` | `-q` | pytest に渡す引数 |

uv の版は入力にせず、部品の中で固定します。全部の repo が同じ版の uv で動きます。

test の結果は `${{ runner.temp }}/python-uv-ci/junit.xml` に書き、artifact `python-uv-ci-junit-<job の名前>` として 14 日
残します。同じ job を matrix で並べると artifact の名前がぶつかるので、その使い方にはまだ対応していません。

## template の当て方と更新

template は、engineering-catalog の tag を指定して当てます。tag の無い commit から描くと、部品の pin の版の comment が
版の名前にならず、Dependabot の pin の検査を通りません。Copier の版は固定して使います。

```sh
# 最初に当てる (template から作っていない repo では、既にある file を上書きするので、差分を PR で見る)
uvx --from copier==9.19.1 copier copy --vcs-ref v0.1.0 --defaults --overwrite gh:kosako/engineering-catalog .

# 新しい版を当てる (repo で足した変更は残る。ぶつかった所には印が入るので、PR で直す)
uvx --from copier==9.19.1 copier update --defaults
```

- template は `--trust` なしで動きます。任意の command を走らせる機能 (Jinja の拡張、`_tasks`、`_migrations`) を使って
  いないためです。
- 既にある file がある repo に、`--overwrite` を付けずに当てると、Copier はぶつかりを知らせて何も書かずに止まります。
- template が置く `ci.yml` の部品の pin は、template の版と同じ commit を指します。Dependabot が先に pin を上げていても、
  同じ版の `copier update` の結果と同じ行になるので、ぶつかりません (Copier 9.19.1 で確かめた)。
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

## まだ書いていないこと

- この組み合わせを選ぶと決まりやすい構造。PoC の段 8 で書きます。
