# 観点の目次

engineering-catalog が扱う観点から、答えのある所を引く索引である。中身は持たない。

- 観点の名前で行を探し、行き先の節を開く。何を見ればよいか決まっていないときは、[出す前の問い](production-readiness.md)から始める。
- 指針の文の終わりの「(見た 2)」は、2 個の product の code か Issue で見たことを示す。「(判断)」は、この repo の選択を示す。
  どちらも無い文は、その文書の「出どころ」の資料が支える。節か指針の頭に「この節は、…を見て書いた」のようにあれば、「守ること」を除くその範囲では、そこに書いた物も根拠になる。資料から取った分は、「出どころ」の説明で分かる。
- 行き先が agent-tools の観点は、別の repo が持つ。どこで分けるかは[下の表](#agent-tools-との境目)にある。
- 表に無い話題は、[持たないもの](#持たないもの)かを先に見る。そこにも無ければ、まだ扱っていない。

## 1. 要求と品質目標

| 観点 | 行き先 |
| --- | --- |
| 利用者、用途、寿命と保守体制 | `product.experience` の [1 枚に書く](guidelines/product.experience.md#1-枚に書く) (対応する環境と言語も)と[機能とデザインを見直す](guidelines/product.experience.md#機能とデザインを見直す)、[DP-5](principles.md#dp-5) |
| 期待する振る舞いと受け入れ条件 | `product.experience` の[受け入れ条件](guidelines/product.experience.md#受け入れ条件) |
| 品質特性の選択と優先順位 | `product.experience` の[優先順位と重さ](guidelines/product.experience.md#優先順位と重さ)、[DP-4](principles.md#dp-4) |
| product の重さに合わせた水準 | `product.experience` の[優先順位と重さ](guidelines/product.experience.md#優先順位と重さ)、要求の README の [product の性質](requirements/README.md#product-の性質) |
| 使いやすさとアクセシビリティ | `product.experience` の[使う人の体験](guidelines/product.experience.md#使う人の体験) (利用者の声も)、`product.experience` の[誰でも使えること](guidelines/product.experience.md#誰でも使えること)、[DP-12](principles.md#dp-12) |

## 2. 設計とアーキテクチャ

| 観点 | 行き先 |
| --- | --- |
| 技術の選定と採用段階 | [DP-1](principles.md#dp-1)、[DP-2](principles.md#dp-2)、[DP-3](principles.md#dp-3)、[技術の表](technologies/README.md)、`design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| 構造、境界と複雑さ | `design.boundaries` の[向き](guidelines/design.boundaries.md#向き)と [interface を置く時期](guidelines/design.boundaries.md#interface-を置く時期)、[DP-9](principles.md#dp-9)、[DP-11](principles.md#dp-11) |
| 横断の決まり | `design.boundaries` の[横断の決まり](guidelines/design.boundaries.md#横断の決まり) |
| 失敗を前提にした設計と取り消せない操作 | `design.failure-handling` の[期限と上限](guidelines/design.failure-handling.md#期限と上限)と[二重と取りこぼし](guidelines/design.failure-handling.md#二重と取りこぼし)、[DP-13](principles.md#dp-13) |
| 外との契約と互換性 | `design.boundaries` の[外との約束](guidelines/design.boundaries.md#外との約束) (利用者向けの文書と変更の知らせも) |
| 実行の形と実行時の契約 | `design.boundaries` の[設定と起動](guidelines/design.boundaries.md#設定と起動) (設定の持ち方と検査)、`ops.running` の[動かす](guidelines/ops.running.md#動かす)、`testing.real-conditions` の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) |
| 判断の記録と文書 | `design.boundaries` の[決めたことと決めていないこと](guidelines/design.boundaries.md#決めたことと決めていないこと)、[DP-10](principles.md#dp-10) |

## 3. 実装

| 観点 | 行き先 |
| --- | --- |
| code の分かりやすさ | agent-tools ([境目](#agent-tools-との境目)) |
| 異常系と防御的な書き方 | 書き方は agent-tools ([境目](#agent-tools-との境目))。設計の問いは `design.failure-handling` の[失敗の 3 つの区別](guidelines/design.failure-handling.md#失敗の-3-つの区別) |
| 規約と言語ごとの書き方 | 要求 [`quality.lint-format`](requirements/quality.lint-format.md)、組み合わせ [python-uv](bundles/python-uv.md) と [node-npm](bundles/node-npm.md)。言語の細目は agent-tools ([境目](#agent-tools-との境目)) |

## 4. データと DB

| 観点 | 行き先 |
| --- | --- |
| データストアの選定、データモデルと表し方 (時刻の扱いを含む) | `data.lifecycle` の[表し方](guidelines/data.lifecycle.md#表し方)。DB の候補は[技術の表](technologies/README.md#表)、決める時期は `design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| 制約、整合性と並行性 | `data.lifecycle` の[制約と同時の書き込み](guidelines/data.lifecycle.md#制約と同時の書き込み) |
| schema の変更と migration | `data.lifecycle` の[変える](guidelines/data.lifecycle.md#変える) |
| backup、restore と消失への備え | `data.lifecycle` の[戻す](guidelines/data.lifecycle.md#戻す) |
| 保持、削除と最小化 | `data.lifecycle` の[消す](guidelines/data.lifecycle.md#消す) |
| 取り込みと派生データ | `data.lifecycle` の[取り込む](guidelines/data.lifecycle.md#取り込む)。派生データの正本と作り直し方は[表し方](guidelines/data.lifecycle.md#表し方)、期限は[消す](guidelines/data.lifecycle.md#消す) |

## 5. QA (検証とテスト)

| 観点 | 行き先 |
| --- | --- |
| test の戦略と配分 | `testing.writing-tests` の[どの test をどれだけ書くか](guidelines/testing.writing-tests.md#どの-test-をどれだけ書くか) |
| test の書き方と技法 | `testing.writing-tests` の[基本は、例を書く test](guidelines/testing.writing-tests.md#基本は例を書く-test)と、続く書き方の節 |
| 本物に近い条件での検証 | [`testing.real-conditions`](guidelines/testing.real-conditions.md) |
| 静的検査 (lint、型) | 要求 [`quality.lint-format`](requirements/quality.lint-format.md)、要求 [`quality.type-check`](requirements/quality.type-check.md) |
| code review と保証の独立性 | agent-tools ([境目](#agent-tools-との境目)) |
| 検証の証跡と検査の効き目 | 要求 [`testing.ci-test-evidence`](requirements/testing.ci-test-evidence.md)。検査の効き目は `testing.writing-tests` の[Flaky な test と、測るもの](guidelines/testing.writing-tests.md#flaky-な-test-と測るもの) |
| 品質の計測と改善 | `testing.writing-tests` の[Flaky な test と、測るもの](guidelines/testing.writing-tests.md#flaky-な-test-と測るもの) |

## 6. delivery (版管理、CI、リリース)

| 観点 | 行き先 |
| --- | --- |
| 版管理と変更の単位 | agent-tools ([境目](#agent-tools-との境目)) |
| 環境と build の再現性 | 組み合わせの README の[組み合わせの約束](bundles/README.md#組み合わせの約束)、始め方は [python-uv](bundles/python-uv.md#始める)、[node-npm](bundles/node-npm.md#始める)。container は `ops.running` の[出す、戻す](guidelines/ops.running.md#出す戻す) |
| CI の pipeline | 要求 [`ci.hardened-workflow`](requirements/ci.hardened-workflow.md)、組み合わせの README の [stack に依らない満たし方](bundles/README.md#stack-に依らない満たし方) |
| 依存の管理と更新 | 要求 [`deps.update-automation`](requirements/deps.update-automation.md) (更新)。選び方は [DP-2](principles.md#dp-2)、[DP-11](principles.md#dp-11)、足す前に見ることは `security.product` の [license と依存](guidelines/security.product.md#license-と依存) |
| deploy、release と切り戻し | `ops.running` の[出す、戻す](guidelines/ops.running.md#出す戻す) (環境の分け方と infra の定義、配布と署名も)。検証用の環境は `testing.real-conditions` の[検証用の環境を作って確かめるとき](guidelines/testing.real-conditions.md#検証用の環境を作って確かめるとき) |
| 共有の部品と template の展開 | 組み合わせの README の[組み合わせの約束](bundles/README.md#組み合わせの約束)、README の[版の約束](../README.md#版の約束) |

## 7. 観測 (Observability)

| 観点 | 行き先 |
| --- | --- |
| log と記録 (監査と LLM の呼び出しの記録を含む) | `ops.running` の [log に出すもの](guidelines/ops.running.md#log-に出すもの)。LLM の記録の項目は `llm.product` の[版と評価](guidelines/llm.product.md#版と評価) |
| metric と dashboard | `ops.running` の[気づく](guidelines/ops.running.md#気づく) |
| trace と処理の流れの追跡 | `ops.running` の[気づく](guidelines/ops.running.md#気づく) |
| alert と、動かなかったことの検知 | `ops.running` の[気づく](guidelines/ops.running.md#気づく)、`design.failure-handling` の[成功と言える形](guidelines/design.failure-handling.md#成功と言える形) |
| health check と自己点検 | `ops.running` の[動かす](guidelines/ops.running.md#動かす)、`testing.real-conditions` の[動き続けるものを起動するとき](guidelines/testing.real-conditions.md#動き続けるものを起動するとき) |

## 8. 運用と信頼性

| 観点 | 行き先 |
| --- | --- |
| 起動、常駐と定期実行 | `ops.running` の[動かす](guidelines/ops.running.md#動かす)。二重の起動は `design.failure-handling` の[二重と取りこぼし](guidelines/design.failure-handling.md#二重と取りこぼし) |
| 信頼性の目標 | `ops.running` の[目標と費用](guidelines/ops.running.md#目標と費用) |
| 障害対応と振り返り | `ops.running` の[障害のとき](guidelines/ops.running.md#障害のとき) |
| 性能、容量と費用 | `ops.running` の[目標と費用](guidelines/ops.running.md#目標と費用)。呼ぶ前に止める上限は `design.failure-handling` の[期限と上限](guidelines/design.failure-handling.md#期限と上限) |
| 運用の自動化と runbook | `ops.running` の[手順を書く](guidelines/ops.running.md#手順を書く) |
| 本番投入前の点検 | [出す前の問い](production-readiness.md#問い) |

## 9. 保守と進化

| 観点 | 行き先 |
| --- | --- |
| refactoring と既存 code の安全な変更 | `testing.writing-tests` の[今ある code を変える前](guidelines/testing.writing-tests.md#今ある-code-を変える前) |
| 構造の崩れを自動で止める | `design.boundaries` の[向き](guidelines/design.boundaries.md#向き) |
| 技術的負債とリスクの記録 | `design.boundaries` の[決めたことと決めていないこと](guidelines/design.boundaries.md#決めたことと決めていないこと)、要求の README の[記録の file の形](requirements/README.md#記録の-file-の形) |
| 見直しと作り直し | `design.boundaries` の[替える、やめる](guidelines/design.boundaries.md#替えるやめる)、[DP-6](principles.md#dp-6) |
| 非推奨と廃止 | `design.boundaries` の[替える、やめる](guidelines/design.boundaries.md#替えるやめる) |

## 10. セキュリティ、プライバシーと法令

| 観点 | 行き先 |
| --- | --- |
| 脅威モデリング、信頼境界と安全な既定値 | `security.product` の[脅威を 1 枚に書く](guidelines/security.product.md#脅威を-1-枚に書く) |
| 認証、認可と session | [`design.auth-boundary`](guidelines/design.auth-boundary.md)、[DP-8](principles.md#dp-8)。守りは `security.product` の[公開する入口](guidelines/security.product.md#公開する入口) (流量と濫用の上限、通信の暗号化と証明書の期限も) |
| 入力の検証と出力の encode | `security.product` の[入力と出力](guidelines/security.product.md#入力と出力)。信頼境界の見分け方は agent-tools ([境目](#agent-tools-との境目)) |
| secret の管理 | `security.product` の[鍵と account](guidelines/security.product.md#鍵と-account) (account と本番に触れる権限も) |
| 供給網と CI の守り | 要求 [`ci.hardened-workflow`](requirements/ci.hardened-workflow.md)、要求 [`deps.update-automation`](requirements/deps.update-automation.md) |
| 脆弱性の発見と対応 | `security.product` の[漏れと脆弱性](guidelines/security.product.md#漏れと脆弱性) |
| データ保護とプライバシー | `data.lifecycle` の[消す](guidelines/data.lifecycle.md#消す)、`security.product` の[漏れと脆弱性](guidelines/security.product.md#漏れと脆弱性) |
| ライセンスと法令 | license は `security.product` の [license と依存](guidelines/security.product.md#license-と依存)、法令は `security.product` の[漏れと脆弱性](guidelines/security.product.md#漏れと脆弱性) |

## 11. LLM を使う機能

| 観点 | 行き先 |
| --- | --- |
| 出力の品質と評価 | `llm.product` の[版と評価](guidelines/llm.product.md#版と評価) |
| model と prompt の変更の管理 | `llm.product` の[版と評価](guidelines/llm.product.md#版と評価) |
| 入力と出力を信頼しない扱い | `llm.product` の[入力と出力を信じない](guidelines/llm.product.md#入力と出力を信じない) |
| 渡す道具、権限と data の範囲 | `llm.product` の[道具と data の範囲](guidelines/llm.product.md#道具と-data-の範囲) |
| 利用量と費用の上限 | `llm.product` の[上限](guidelines/llm.product.md#上限) (長さと手数)、`design.failure-handling` の[期限と上限](guidelines/design.failure-handling.md#期限と上限) (費用) |
| 透明性と説明責任 | `llm.product` の[使う人に伝える](guidelines/llm.product.md#使う人に伝える) |

## 12. AI agent による開発の進め方

| 観点 | 行き先 |
| --- | --- |
| agent が読む文書と context | 組み合わせの README の [product の AGENTS.md](bundles/README.md#product-の-agentsmd) |
| 事前の規約と事後の検査の組み合わせ | 組み合わせの README の [product の AGENTS.md](bundles/README.md#product-の-agentsmd)、要求の README の[確認の種別](requirements/README.md#確認の種別) |
| agent の権限と隔離 | agent-tools ([境目](#agent-tools-との境目)) |
| 作業の単位と人の判断 | agent-tools ([境目](#agent-tools-との境目)) |
| process の規模に合わせた縮め方 | 縮めるのは作る範囲だけで、`product.experience` の[優先順位と重さ](guidelines/product.experience.md#優先順位と重さ)にある。進め方は agent-tools ([境目](#agent-tools-との境目)) |

## agent-tools との境目

[agent-tools](https://github.com/kosako/agent-tools) は、AI agent の動かし方と、code の書き方と review の判定を持つ別の repo である。
code の細目は、その中の [production レール](https://github.com/kosako/agent-tools/tree/main/shared/skills/personal-production-rail) にある。

| 話題 | engineering-catalog が持つもの | agent-tools が持つもの |
| --- | --- | --- |
| 設計と code | 何を選ぶか、どこで分けるか、どこまで作るか | 決めたものの書き方。読みやすさ、例外の書き方、言語の細目 |
| review | 設計を決めるときに見る所 | 変更ごとの判定、指摘の重さ、AI どうしの review の決まり |
| 認証、認可、課金 | 中心の機能との分け方と、公開する入口の守り | ある変更が分け方を崩しているか、断るべき操作を通していないかの判定 |
| test | どの書き方がどの場面に合うか、本物をいつ使うか | 変更に test が足りているか、mock が本物と違う形を返していないか、根拠の無い文言を固定していないかの判定 |
| 入力と出力 | 検査の仕方と、出す先ごとの encode | 信頼境界の見分け方と、検証を省いた変更の判定 |
| CI の設定 | 要求の条件と、それを満たす template | `timeout-minutes` と `concurrency` の有無を見る `personal-ci-check`、手元の runner を public な repo に登録しない `personal-ci-runner` |
| 依存の更新 | 要求の条件と、更新の設定 | 更新の PR の review の振り分けと pin の検査。どちらも Dependabot の PR だけを扱うので、ほかの bot に替えると使えない |
| 定期の監査 | 要求の条件と、外したことを書く記録の file の形 | product が採用した版の要求と比べる監査。読むのは、ID が `quality.` か `testing.` で始まる要求だけ |
| 変更の単位 | 要求しない | commit、PR、merge の前の検査、人の判断を求める所 |
| agent に渡すもの | product の `AGENTS.md` に書くこと | 権限と隔離、作業の渡し方、git で追跡しない手元の参照先の雛形 |

2 つの文が食い違って見えるときは、場面で読み分ける。

- 何を選ぶか、どこで分けるか、どこまで作るかは、[設計の考え方](principles.md)で決める。理由を持って決めたことは、code を書く場面と
  review の場面では前提として扱う。
- 決めたものを code に書く場面と review の場面では、production レールの細目で判定する。それでも分かれるときは、ここでは決めない。

## 持たないもの

次のものは、書き忘れではなく、持たないと決めた。

- product ごとの仕様、計画、状態、点検の結果。product の repo か、この repo の外に置く。
- 検査を定期的に動かす仕組みと、この repo から product への自動の PR。product の作業は、その product の repo で進める。
- product の成熟度の段や点数。[性質](requirements/README.md#product-の性質)に当たるかどうかで、当てる問いが決まるためである。
- 組織と人の育成、環境負荷、model の学習、地域をまたぐ冗長、本番でわざと壊す実験。大元の外に置く。
- 業界と地域の法令の中身。確かめる問いと、公式の資料への link だけを書く。
