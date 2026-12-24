# engineering-catalog

production の software を作るための、決め方の文書と、CI の部品と template を持つ。水準は、業界、会社、規模に依らない大元に
置く。product は、自分の性質に合わせて省くか足す。使ってみて合わない所は直す。

## 使える stack

| stack | 新しい product | 今ある product |
| --- | --- | --- |
| Python + uv | [始める](docs/bundles/python-uv.md#始める) | [当てる](docs/bundles/python-uv.md#今ある-product-に当てる) |
| TypeScript か JavaScript + npm | [始める](docs/bundles/node-npm.md#始める) | [当てる](docs/bundles/node-npm.md#今ある-product-に当てる) |
| ほか | [stack がまだ無いとき](docs/bundles/README.md#stack-がまだ無いとき) | 同じ |

設計がこれでよいか、本番に出してよいかは、[設計を確かめる、本番に出してよいかを確かめる](docs/production-readiness.md)から始める。
答えと根拠は、product の `docs/product.md` に残る。

## もっと知りたいとき

- [設計の考え方](docs/principles.md): なぜそう選ぶか。
- [要求](docs/requirements/README.md): 合否のある基準。
- [観点の目次](docs/README.md): 知りたいことから、指針と要求を引く。持たないものもここにある。
- [技術の表](docs/technologies/README.md): 替えにくい技術の候補と、合わないときの次。
- [組み合わせ](docs/bundles/README.md): 部品と template が、どの stack でも守る約束。product の `AGENTS.md` の例もここにある。
- [AGENTS.md](AGENTS.md): この repo を直すときの決まり。

## 版の約束

repo 全体で 1 つの版を、git の tag で付ける。文書も部品も template も、採用した tag のものを使う。更新は、product の
Dependabot が部品の pin の PR で届ける。何が変わり、何を直せばよいかは、GitHub の release の説明にある。

| 約束する。変えるときは、release の説明の頭に書く | 約束しない。断りなく変える |
| --- | --- |
| 部品の path、入力の名前と値と既定、product に求めるもの (node-npm では [script 4 つの名前](docs/bundles/node-npm.md#部品が呼ぶ-script)、環境変数 `JUNIT_FILE`、`devEngines.runtime`) | 部品の step の順、文言、log |
| check の名前 `test`、artifact の名前と期間 | JUnit XML の中の、件数の属性 |
| template の質問の名前と、答えの意味 | template の comment |
| 要求の ID と条件の番号、`DP-n`、性質の ID、指針の ID、技術の ID | 指針の「守ること」の番号、問いの番号、文の言い回し |
| 記録の file の `schema_version: 1` の形 | `docs/product.md` の書き方の細目 |
| 見出し「型の検査を始める」「検査を見送る」「記録の file の形」「外すときの記録の置き場」と、要求の文書の 5 つの節の見出し | ほかの見出し、`scripts/`、`tests/`、この repo の CI |

- 約束を壊す変更と、product の CI が新しく落ちうる変更は、今の `0.x` では minor、`1.0.0` からは major で出す。落ちる場合と
  直し方も、release の説明の頭に書く。
- 今の呼び方のまま動く入力や部品の追加と、要求の条件 (「当てはまる repo」を含む) の変更は minor、部品と template の、結果が変わらない直しは patch にする。
- 要求の条件を変えない文章の直しも、product の答えか、することが変わるなら patch にする。問い、性質の条件、要求の「確かめ方」、指針の「守ること」の意味を変える直しが当たる。
  変更ごとでなく、まとめて 1 回出し、答え直す問いを release の説明に書く。
- 答えも、することも変わらない文章の直し (誤字、言い回し、link) だけなら、tag を切らない。出した tag は、消さず、動かさない。

## License

[MIT](LICENSE)
