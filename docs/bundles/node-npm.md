# node-npm (Node.js + npm)

TypeScript か JavaScript の product で、[要求](../requirements/README.md) を満たす CI と設定を置く手順である。どの組み合わせにも共通の約束と、
stack に依らない満たし方は、[組み合わせの README](README.md) にある。当てた product はまだ無い。

| この組み合わせが決めること | product が選ぶこと |
| --- | --- |
| npm、script の名前 4 つ、CI の job `test` の中身 | lint、整形、型、test の道具、Node の版、build、framework、DB、認証、動かす場所 |

## 当てはまる repo

- root に `package.json` と `package-lock.json` が 1 つずつある。
- 依存を npm で入れ、CI を GitHub Actions で動かす。pnpm と Yarn の repo には当てはまらない。
- 部品の CI で確かめている Node は 26 だけ。ほかの版では、最初の PR で通ることを見る。

## 始める

Node 26 と [uv](https://docs.astral.sh/uv/getting-started/installation/) が入った machine で、空の directory から始める。uv は template を入れるためだけに使う。1 行目の `demo-app` を product の名前に替えて、全部を貼る。

```sh
name=demo-app && mkdir "$name" && cd "$name" && git init -b main &&
uvx --from copier==9.19.1 copier copy --vcs-ref v0.4.1 --defaults --data template=node-npm gh:kosako/engineering-catalog . &&
mkdir src test && echo 'node_modules/' > .gitignore && echo '*.md' > .prettierignore &&
printf 'min-release-age=7\nignore-scripts=true\nsave-exact=true\n' > .npmrc &&
cat > package.json <<JSON &&
{
  "name": "$name",
  "version": "0.0.0",
  "private": true,
  "type": "module",
  "devEngines": { "runtime": { "name": "node", "version": ">=26 <27" } },
  "scripts": {
    "lint": "oxlint",
    "format:check": "prettier --check .",
    "typecheck": "tsc --noEmit",
    "test": "node --test \"test/**/*.test.ts\"",
    "test:ci": "node --test --test-reporter=spec --test-reporter-destination=stdout --test-reporter=junit --test-reporter-destination=\"\$JUNIT_FILE\" \"test/**/*.test.ts\""
  }
}
JSON
cat > tsconfig.json <<'JSON' &&
{
  "compilerOptions": {
    "target": "es2025",
    "lib": ["es2025"],
    "module": "nodenext",
    "types": ["node"],
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "verbatimModuleSyntax": true,
    "erasableSyntaxOnly": true,
    "allowImportingTsExtensions": true,
    "skipLibCheck": true,
    "noEmit": true
  },
  "include": ["src", "test"]
}
JSON
cat > .oxlintrc.json <<'JSON' &&
{
  "categories": { "correctness": "error" },
  "options": { "typeAware": true, "denyWarnings": true },
  "rules": {
    "typescript/no-floating-promises": [
      "error",
      {
        "allowForKnownSafeCalls": [
          {
            "from": "package",
            "package": "node:test",
            "name": ["test", "it", "describe", "suite"]
          }
        ]
      }
    ],
    "typescript/no-misused-promises": "error"
  }
}
JSON
echo 'export const add = (a: number, b: number): number => a + b;' > src/sample.ts &&
cat > test/sample.test.ts <<'TS' &&
import assert from "node:assert/strict";
import { test } from "node:test";
import { add } from "../src/sample.ts";

test("2 つの数を足す", () => assert.equal(add(1, 2), 3));
TS
npm install --save-dev typescript @types/node@26 oxlint oxlint-tsgolint prettier &&
npm run lint && npm run format:check && npm run typecheck && npm test
```

最後の行が、CI と同じ検査である。通ったら次の順に進める。

1. product の `AGENTS.md` を書く ([例](README.md#product-の-agentsmd))。
2. 全部を commit して GitHub に push する。`package-lock.json` と `.copier-answers.yml` も commit に入れる。
3. branch を切って PR を 1 本出す。check `test` が緑になったら、GitHub の設定で `main` の必須の check に `test` を足す。

## 今ある product に当てる

先に誤りの数を数え、直すか見送るかを決めてから PR にする。今使っている Node と [uv](https://docs.astral.sh/uv/getting-started/installation/) が入った machine で、作業中の変更が無い状態から始める。

### 1. template を入れる

```sh
test ! -e .copier-answers.yml && git switch -c adopt-engineering-catalog &&
uvx --from copier==9.19.1 copier copy --vcs-ref v0.4.1 --defaults --overwrite --data template=node-npm gh:kosako/engineering-catalog . &&
git status --short && git diff -- .github
```

`.copier-answers.yml` が既にあれば、何もせずに止まる。[別の template を使っている repo](README.md#別の-template-を使っている-repo) の形に替える。`ci.yml` が既にあれば、template は書き換えない。`dependabot.yml` は置き換わるので、自分で足していた設定は、差分を見て戻す。
更新の bot がほかに動いていないかを、設定の file と最近の PR で見る。動いていれば、どちらか 1 つにする。

### 2. 自分の CI の隣に置く

自分の `ci.yml` があって、template の `ci.yml` が置かれなかった repo だけの手順である。別の名前の file として足す。

```sh
test ! -e .github/workflows/engineering-catalog.yml && d=$(mktemp -d) &&
uvx --from copier==9.19.1 copier copy --quiet --vcs-ref v0.4.1 --defaults --data template=node-npm gh:kosako/engineering-catalog "$d" &&
sed 's/^name: CI$/name: engineering-catalog/' "$d/.github/workflows/ci.yml" > .github/workflows/engineering-catalog.yml
```

この文書の「`ci.yml`」は、以降この file に読み替える。同じ名前の file が既にあれば、何も書かずに止まる。その時は、使っていない名前に替える。

自分の workflow がある repo では、最後に [2 つの重なり](README.md#今ある-ci-の隣に置くとき)を見る。

### 3. script と Node の版を書く

道具はそのままでよく、[script の名前](#部品が呼ぶ-script) だけを合わせる。足りない道具は、[既定の例](#既定の例) から選び、`npm install --save-dev` で入れる。
下は既定の例の値である。`=` の後ろを、今 product が使う command と、動かしている Node の版に替える。

```sh
npm pkg set 'scripts.lint=oxlint' 'scripts.format:check=prettier --check .' 'scripts.typecheck=tsc --noEmit' &&
npm pkg set 'scripts.test:ci=node --test --test-reporter=spec --test-reporter-destination=stdout --test-reporter=junit --test-reporter-destination="$JUNIT_FILE" "test/**/*.test.ts"' &&
npm pkg set 'devEngines.runtime.name=node' 'devEngines.runtime.version=>=26 <27'
```

`tsconfig.json` は今あるものを使い、`include`、`strict`、`noEmit` だけを見る。無ければ「始める」のものを置く。
それは `"type": "module"` の repo 向けなので、違うなら `module` と `verbatimModuleSyntax` を合わせる。

### 4. 数えて、直すか見送るかを決める

CI は最初の失敗で止まり、後ろの検査の誤りが見えない。依存を CI と同じ形で入れ、4 つとも止めずに走らせる。

```sh
npm ci --include=dev --ignore-scripts &&
(export npm_config_if_present=false ; npm run lint ; npm run format:check ; npm run typecheck ; JUNIT_FILE="$(mktemp)" npm run test:ci)
```

| 検査 | すぐに直せないとき |
| --- | --- |
| 整形 | `npx prettier --write .` で一度にそろえる。ほかの作業とぶつかるなら [見送る](#検査を見送る) |
| lint | 誤りの行を 1 行の comment (`// oxlint-disable-next-line <規則>`) で黙らせる。多すぎる規則だけは、道具の設定の `overrides` で、今ある file に絞って `off` にする。その file に足した code には規則が効かないので、足した行も review で見る。どちらも減らすだけにする。lint の道具がまだ無ければ [見送る](#検査を見送る) |
| 型 | 誤りが一部の file にまとまっていれば、その file の頭に `// @ts-nocheck` を書いて外し、記録の file に `quality.type-check` の `3` を書く。全体に散っていれば [見送る](#検査を見送る) |
| test | 見送れない。落ちる test を先に直す |

### 5. PR を出す

product の `AGENTS.md` に、[例](README.md#product-の-agentsmd) のうち足りない行を足す。設計を確かめる 2 行は、そのまま写す。
PR の check `test` が緑になったら、GitHub の設定で `main` の必須の check に `test` を足す。これで終わりである。

## 部品が呼ぶ script

部品は道具の名前を知らない。`package.json` の次の 5 つだけを使うので、道具は product の中だけで替えられる。

| product が用意するもの | 決まり |
| --- | --- |
| script `lint` | 指摘があれば 0 以外で終わる |
| script `format:check` | ずれがあれば 0 以外で終わる。file を書き換えない |
| script `typecheck` | 型の誤りがあれば 0 以外で終わる |
| script `test:ci` | test を走らせ、JUnit XML を環境変数 `JUNIT_FILE` の path に書く。test が落ちたら 0 以外で終わる |
| `devEngines.runtime` | `name` を `node` に、`version` を Node の版の範囲にする |

- script が無ければ CI は落ちる。中身の無い script (`"lint": "true"` など) は通るので、review で見る。`test:ci` の出力を `tee` などに渡すと、test が落ちても 0 で終わる。
- Node の版は `devEngines.runtime` だけに書く。範囲に合わない Node では、[npm が手元でも止まる](https://docs.npmjs.com/cli/v11/configuring-npm/package-json#devengines)。
  `.nvmrc` と `.node-version` は、手元の道具の設定によって無視されていた。(見た 3)
- `test:ci` は `test` とは別の script にする。`node --test` は、file の指定の後ろに足した `--test-reporter` を無視するため。
- 同じ job を matrix で並べる形には対応していない。結果の artifact の名前がぶつかるため。
- 走った test が 0 件なら CI は落ちる。node:test では、空の `describe` だけのときも落ちる。中に test の無い file は、
  最後まで動けば 1 件の合格になるので落ちない。[node:test がそう数える](https://nodejs.org/docs/latest-v26.x/api/test.html#test-runner-execution-model)ためである。
  test の名前に制御文字があると、XML が壊れ、「test の結果を読めない」で落ちる。

依存の install script は、CI では走らない。native の module のように要る依存があれば、`npm approve-scripts <名前>` で `package.json` に許可を
残す。そのうえで、`test:ci` の頭に `npm rebuild <名前> --ignore-scripts=false && ` を足す。手元でも、入れた後に 1 回走らせる。
許可は版ごとに付く。npm 11 では、許可が無くても警告だけで走る。更新の PR で警告が出たら、付け直す。

## 既定の例

「[始める](#始める)」の設定の組である。通して確かめた版は、typescript 7.0.2、oxlint 1.98.0、oxlint-tsgolint 7.0.2009、prettier 3.10.3。

| 担うこと | 既定の例 | 替えるとき |
| --- | --- | --- |
| Node | 26 | 動かす場所が 24 までのとき。production では [LTS の版だけ](https://nodejs.org/en/about/previous-releases) を使う。27 が LTS になる 2027-10 に見直す |
| 型 | TypeScript 7 の `tsc --noEmit` | ESLint を使うなら 6.0 |
| lint | Oxlint と oxlint-tsgolint | framework の規則や自作の規則が要るなら、ESLint と typescript-eslint |
| 整形 | Prettier 3 | product の好みでよい。Markdown は `.prettierignore` で外してある |
| test | node:test | `.tsx` か bundler を使うなら Vitest。Node は [`.tsx` を動かせない](https://nodejs.org/api/typescript.html) |

TypeScript と lint の道具は、組で選ぶ。typescript-eslint は [TypeScript 6.1 より前](https://typescript-eslint.io/users/dependency-versions/) だけに対応し、7 と
一緒には入らない。Oxlint の型を使う規則は [TypeScript 7 の実装](https://oxc.rs/docs/guide/usage/linter/type-aware) で動く。前者が 7 に対応したら、見直す。

React などの画面を持つ product では、次の 3 つを替える。(判断)

- test は Vitest にする。`test:ci` は `vitest run --reporter=default --reporter=junit --outputFile.junit="$JUNIT_FILE"` と書く。
- `tsconfig.json` は、`module` を `esnext`、`moduleResolution` を `bundler` にし、`jsx` と、`lib` の `dom` を足す。`module` と
  `moduleResolution` は、bundler を使うときの [公式の勧め](https://www.typescriptlang.org/docs/handbook/modules/guides/choosing-compiler-options.html) に沿う。
  同じ page は、`package.json` に `"type": "module"` を書かないことも勧める。消すかは、使う bundler の文書を見て決める。
- framework が lint の設定を配っていれば、ESLint と TypeScript 6.0 の組にし、それを読む。

設定には、次の理由がある。

- 動かすのは TypeScript の source そのもので、JavaScript への変換が無い。`enum` のように、型を消すだけでは動かない書き方は使えない。
  import には `.ts` を付ける。npm に公開する package には変換が要るので、build の script と設定を足す。
- `.npmrc` の `min-release-age` は、公開から 7 日たっていない版を手元で入れないため。`npm ci` は lock のとおりに入れ、日数を見ない。
  急ぐ security の修正だけは、`npm install --min-release-age=0 <名前>@<版>` で入れる。
- `.npmrc` の `ignore-scripts` は、手元を CI と同じにするため。自分の script の `pretest` のような前後の script も走らなくなる。
- `.npmrc` の `save-exact` は、版を範囲でなく 1 つに決めて書くため。[Prettier の勧め](https://prettier.io/docs/install) でもある。
- `no-floating-promises` の例外は、node:test の `test()` が Promise を返すため。test を飛ばすときは、`test.skip()` でなく
  `test("名前", { skip: "理由" }, …)` と書く。`test.skip()` は例外に入らず、理由も残らない。

## 要求をどう満たすか

ここに無い条件は、どの組み合わせでも同じ満たし方をする ([stack に依らない満たし方](README.md#stack-に依らない満たし方))。

| 条件 | どう満たすか |
| --- | --- |
| [deps.update-automation](../requirements/deps.update-automation.md) の 2 | template の `dependabot.yml` が、`npm` と `github-actions` を見る |
| [quality.lint-format](../requirements/quality.lint-format.md) の 1、4 | 部品が `npm run lint` と `npm run format:check` を走らせる |
| quality.lint-format の 2 | 道具の版は `package-lock.json`、設定は repo の中の file が決める。手元の `npm run lint` と同じ検査になる |
| quality.lint-format の 3 | 共通の規則を配らないので、当てはまらない |
| [quality.type-check](../requirements/quality.type-check.md) の 1、2 | 部品が `npm run typecheck` を走らせる。版は `package-lock.json`、設定は `tsconfig.json` が決める |
| quality.type-check の 3、4、5 | `tsconfig.json` の `include` と `strict` で満たし、review で見る ([型の検査を始める](#型の検査を始める)) |
| [testing.ci-test-evidence](../requirements/testing.ci-test-evidence.md) の 1 | 部品が `npm run test:ci` を走らせる |

## 検査を見送る

lint、整形、型の検査は見送れる。`ci.yml` の、部品を呼ぶ step の `with:` で、`lint-check`、`format-check`、`type-check` を `"false"` にする。
同じ PR で、product の `.github/engineering-catalog.yaml` に例外を書く。形は [要求の README](../requirements/README.md#記録の-file-の形) にある。
`requirement` は、lint と整形なら `quality.lint-format`、型なら `quality.type-check` にする。`condition` は、整形なら `4`、lint と型なら `1` にする。
0 件になったら値を `"true"` に戻し、同じ PR で例外を消す。
JavaScript だけの repo には、型の検査の要求が当てはまらない。`type-check` を `"false"` にし、例外は書かない。

## 型の検査を始める

1. `tsconfig.json` の `include` に本体の directory を全部書き、`strict` を `true` にする。引数の型の書き漏れが誤りになる。
2. `npm run typecheck` を走らせ、型の情報が無い library の誤り (`TS7016`) を先に片付ける。
   `@types/<library の名前>` があれば、`npm install --save-dev` で入れる。無いときだけ、`src/types/<library の名前>.d.ts` に
   `declare module "<library の名前>";` と、外した理由の comment を書く。
3. 残った誤りを直す。すぐに直せなければ、[数えて決める表](#4-数えて直すか見送るかを決める)の「型」のとおりにする。

部品は `tsconfig.json` の中を見ない。`include` が本体の全部を指すか、`noImplicitAny` を `false` に戻していないか (型の書き漏れも `TS7016` も消える)、
file の全体を黙らせる `// @ts-nocheck` が記録なしに増えていないかは、review で見る。1 行だけの `// @ts-expect-error` は、外したことに数えない。

## 更新する

部品の pin は Dependabot が PR で上げる。`ci.yml` は product の file なので、template の更新では変わらない。

1. Dependabot が出した、部品の pin を上げる PR を merge する。先に release の説明の頭を読み、新しく落ちる場合があれば直す。
2. 別の branch で、`dependabot.yml` を同じ版に上げる。作業中の変更が無い状態で走らせる。
   `--vcs-ref` は、1 で merge した pin の行の終わりにある版にする。その版の tag でこの文書を読めば、下のままでよい。[記録の file を分けた repo](README.md#別の-template-を使っている-repo) では、`--answers-file` も付ける。

   ```sh
   uvx --from copier==9.19.1 copier update --defaults --vcs-ref v0.4.1 &&
   git status --short
   ```

3. `UU` の file があれば競合している。Copier は競合しても exit 0 で終わるので、必ず見る。直して PR にする。

Node の版は Dependabot が上げない。`devEngines.runtime` と `@types/node` の major を、同じ PR で手で上げる。
Oxlint の型を使う規則は、[patch や minor の更新でも変わりうる](https://oxc.rs/docs/guide/usage/linter/versioning)。指摘が増えたら、更新の PR の中で直す。
