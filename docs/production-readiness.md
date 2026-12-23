# 設計を確かめる、本番に出してよいかを確かめる

product の設計を決める前か変える前と、本番に出す前に開く。設計なら「変えるものから引く」、出す前なら「問い」から始める。
どちらも、product が採用した版の tag で読む。まだ採用していなければ、最新の tag で読む。文の終わりの「(見た 2)」と「(判断)」の意味は
[目次](README.md)の頭に、`test` や `記録` の意味は[確認の種別](requirements/README.md#確認の種別)にある。

## 変えるものから引く

当たる行の文書を全部開き、先頭の「守ること」から読む。性質で増える決まりがあるので、答える前に「省く、足す」まで読む。

| 変えるもの | 開く所 |
| --- | --- |
| login、権限、料金の plan による出し分け | [`design.auth-boundary`](guidelines/design.auth-boundary.md)。課金の部品の分け方は [DP-8](principles.md#dp-8) |
| 外の service (決済も) を呼ぶ所、取り消せない操作、定期の仕事 | [`design.failure-handling`](guidelines/design.failure-handling.md)。外の service なら、相手を 1 つの module に閉じる [`design.boundaries`](guidelines/design.boundaries.md) と、merge の前に本物を呼ぶ [`testing.real-conditions`](guidelines/testing.real-conditions.md) も |
| module の分け方、依存の向き、設定 | [`design.boundaries`](guidelines/design.boundaries.md) |
| data の置き場と形、消し方 | [`data.lifecycle`](guidelines/data.lifecycle.md)。置き場を選ぶなら、[技術の表](technologies/README.md#表)と、`design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| 替えにくい技術を足す | [技術の表](technologies/README.md)。無ければ [DP-1](principles.md#dp-1) と、`design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| LLM を呼ぶ機能 | [`llm.product`](guidelines/llm.product.md) |
| 知らない人が届く入口、鍵 | [`security.product`](guidelines/security.product.md) |
| 画面、command の使い勝手 | [`product.experience`](guidelines/product.experience.md) |
| 出し方、動かす場所 | [`ops.running`](guidelines/ops.running.md)。場所を選ぶなら、`design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| どれでもない | [DP-1](principles.md#dp-1) の問い (後から変えにくいか) だけを当てる |

## 答えの形

設計を確かめたら、次のどれかで答える。文書に無いことは「ここでは決めない」と答え、一般論で埋めない。
変えにくい決定なら、product の `docs/product.md` の「決めたこと」か「まだ決めないこと」に 1 行足す。
技術の選定だけは、[選定の記録](technologies/README.md#選定の記録の形)に書く。`docs/product.md` が無ければ、[下の見本](#product-の-1-枚の形)から作る。

| 答え | 書くこと |
| --- | --- |
| 合う | 根拠の ID。例: `DP-9`、`data.lifecycle` の「戻す」 |
| 合わない | ID と、合わせるために最小で変える所を 1 つ |
| ここでは決めない | product が決めることと、決めるきっかけ。code の書き方なら、[agent-tools との境目](README.md#agent-tools-との境目)を案内する |

## 問い

最初に本番で動かす前と、性質が 1 つ増えたときに答える。何も無ければ年 1 回、答え直す。(判断)

1. [product の性質](requirements/README.md#product-の性質)の表で、当たる性質を選ぶ。
2. A の 9 問に答える。B から I は、当たる性質の 2 問だけに答える。答えは「はい」「まだ」「やらない」「当てはまらない」から選ぶ。
   順に、根拠、Issue、理由と見直すきっかけ、無い性質か事実を添える。例えば、設定の無い product の A6 は「当てはまらない」になる。
   A7 は鍵と account を別々に見て、両方とも無いときだけ「当てはまらない」にする。
3. 答えを product の `docs/product.md` に書く。形は[下の見本](#product-の-1-枚の形)にある。

| 番号 | 問い | 根拠に見せるもの | 引く先 |
| --- | --- | --- | --- |
| A1 | 誰が何のために使い、止まると何が困り、やめるときに何を消して何を返すか | 記録: `docs/product.md` の「前提」 | [`product.experience`](guidelines/product.experience.md#1-枚に書く) |
| A2 | 変更は、lint、型、test、CI の守りを通ってから入るか | 機械: 直近の merge の CI の run。review: workflow と更新の設定を、各要求の「確かめ方」で見る | 要求 [`quality.lint-format`](requirements/quality.lint-format.md)、[`quality.type-check`](requirements/quality.type-check.md)、[`testing.ci-test-evidence`](requirements/testing.ci-test-evidence.md)、[`ci.hardened-workflow`](requirements/ci.hardened-workflow.md)、[`deps.update-automation`](requirements/deps.update-automation.md)。test の書き方は [`testing.writing-tests`](guidelines/testing.writing-tests.md) |
| A3 | 同じ commit から、別の machine で同じものを作れるか | 機械: lock と言語の版の file があり、CI が同じ command で通る | [組み合わせの約束](bundles/README.md#組み合わせの約束) |
| A4 | 本番と同じ作り方、同じ条件で 1 回動かしたか | 記録: 動かした日、commit、見た範囲 | [`testing.real-conditions`](guidelines/testing.real-conditions.md#起動の環境) |
| A5 | 1 つ前の版に戻したことがあるか。戻せない変更はどれか | 記録: 戻した日と手順 | [`ops.running`](guidelines/ops.running.md#出す戻す) |
| A6 | 設定を間違えたとき、書き込む前に止まるか | test: 誤りの設定と、無い file を渡す | [`design.boundaries`](guidelines/design.boundaries.md#設定と起動) |
| A7 | 鍵が漏れたら、どの順で替えるか。本番に触れる account は多要素認証か | 記録: 替えた日と手順。account は人が見て答える | [`security.product`](guidelines/security.product.md#鍵と-account) |
| A8 | 失敗した理由が後から分かり、その記録に鍵や私的な中身が無いか | test: 鍵と本文に入れた目印の文字列が、log に出ない | [`ops.running`](guidelines/ops.running.md#log-に出すもの) |
| A9 | まだ決めていないことに、5 つの欄が全部あるか。期日を過ぎたものは無いか | 記録: 「まだ決めないこと」の表 | [`design.boundaries`](guidelines/design.boundaries.md#決めたことと決めていないこと) |
| B1 `data` | backup から別の場所に戻し、中身を照合したか | 記録: 戻した日、件数、かかった時間 | [`data.lifecycle`](guidelines/data.lifecycle.md#戻す) |
| B2 `data` | 1 つ前の版の data から上げられ、版が合わなければ書く前に止まるか | test: 前の版の data から上げる | [`data.lifecycle`](guidelines/data.lifecycle.md#変える) |
| C1 `people` | 何を、何のために、いつまで持ち、どこへ送り、どう消すか | 記録: data の一覧。test: 消す操作で派生も消える | [`data.lifecycle`](guidelines/data.lifecycle.md#消す) |
| C2 `people` | 漏れたとき、誰に、何を、いつまでに知らせるか | 記録: 連絡の手順 | [`security.product`](guidelines/security.product.md#漏れと脆弱性) |
| D1 `network` | どの入口を誰が通れるかを、server の側で毎回見ているか | test: 他人の data の ID を渡しても断られる | [`security.product`](guidelines/security.product.md#公開する入口)、[`design.auth-boundary`](guidelines/design.auth-boundary.md) |
| D2 `network` | 守る物、入口、越えられたら困る境目を書いたか | 記録: 脅威の 1 枚 | [`security.product`](guidelines/security.product.md#脅威を-1-枚に書く) |
| E1 `unattended` | 期限までに成功しなかったことを、別の仕組みが知らせるか | 記録: わざと止めて届いた知らせ | [`ops.running`](guidelines/ops.running.md#気づく) |
| E2 `unattended` | 二重に起動したとき、途中で止まったとき、どうなるか | test: 2 つ同時に起こす。途中で止めて、もう一度起こす | [`design.failure-handling`](guidelines/design.failure-handling.md#二重と取りこぼし) |
| F1 `external` | 期限、回数、大きさ、費用に上限があるか | test: 上限で止まる | [`design.failure-handling`](guidelines/design.failure-handling.md#期限と上限) |
| F2 `external` | 取り消せない操作は、2 回届くのと届かないのと、どちらを許すか | 記録: 決めた 1 行。test: 2 回呼ぶ | [`design.failure-handling`](guidelines/design.failure-handling.md#二重と取りこぼし) |
| G1 `ui` | 主な作業を、keyboard だけ、文字 200%、読み上げで終えられるか | 記録: 試した版と結果 | [`product.experience`](guidelines/product.experience.md#誰でも使えること) |
| G2 `ui` | 進行中、空、失敗、古い、が見分けられ、消した後に戻せるか | test: 4 つの状態を出す。消して戻す | [`product.experience`](guidelines/product.experience.md#使う人の体験) |
| H1 `publish` | 公開の前に、できた物を新しい環境に入れて動かしたか | 機械: 公開の workflow の run | [`ops.running`](guidelines/ops.running.md#出す戻す) |
| H2 `publish` | 何を約束し、壊す変更をどう知らせるか。license は合うか | 記録: 約束の表と、release の説明 | [`design.boundaries`](guidelines/design.boundaries.md#外との約束)、[`security.product`](guidelines/security.product.md#license-と依存) |
| I1 `llm` | 渡した道具と data は要るものだけか。出力を検査し、出力だけで取り消せないことをしないか | 記録: 見えている道具の一覧。test: 壊れた出力と、途中で切れた出力を渡す | [`llm.product`](guidelines/llm.product.md#道具と-data-の範囲) |
| I2 `llm` | model か prompt を替える前に、比べる例があるか | 記録: 例の file と、前の結果 | [`llm.product`](guidelines/llm.product.md#版と評価) |

- 出してよいかは、product の人が決める。「まだ」を残して出すなら、その理由を 1 行書く。点数は付けない。
- 守りの抜けになる「まだ」と「やらない」は、repo に書かず手元に残す。A2 の CI と依存の更新、A7、C2、D1、D2 などが当たる。
  private な repo でも同じにする ([外すときの記録の置き場](requirements/README.md#外すときの記録の置き場))。

## 出した後のきっかけ

| きっかけ | 開く所 |
| --- | --- |
| data が消えた、版を戻した、使う人が先に気づいた、同じ失敗が 2 回起きた | `ops.running` の[障害のとき](guidelines/ops.running.md#障害のとき) |
| 自分以外が毎日使い始めた | `ops.running` の[目標と費用](guidelines/ops.running.md#目標と費用)、`product.experience` の[1 枚に書く](guidelines/product.experience.md#1-枚に書く) |
| 性質が 1 つ増えた | 上の[問い](#問い)のうち、その性質の 2 問 |
| 脆弱性の知らせが来た、鍵が漏れた | `security.product` の[漏れと脆弱性](guidelines/security.product.md#漏れと脆弱性) |
| 外の service か model が終わる、替えたい | `design.boundaries` の[替える、やめる](guidelines/design.boundaries.md#替えるやめる)、`llm.product` の[版と評価](guidelines/llm.product.md#版と評価) |
| 費用か処理の時間が、見込みの 2 倍になった | `ops.running` の[目標と費用](guidelines/ops.running.md#目標と費用) |
| 向きに反する import が増えた、同じ所を続けて直した | `design.boundaries` の[向き](guidelines/design.boundaries.md#向き)、`testing.writing-tests` の[今ある code を変える前](guidelines/testing.writing-tests.md#今ある-code-を変える前) |
| 外との約束を壊す変更をする、機能か service をやめる | `design.boundaries` の[外との約束](guidelines/design.boundaries.md#外との約束)と[替える、やめる](guidelines/design.boundaries.md#替えるやめる) |
| 「まだ決めないこと」のきっかけが来た | `design.boundaries` の[決めたことと決めていないこと](guidelines/design.boundaries.md#決めたことと決めていないこと) |
| Flaky な test が出た、CI が待てないほど遅い | `testing.writing-tests` の[Flaky な test と、測るもの](guidelines/testing.writing-tests.md#flaky-な-test-と測るもの) |
| agent が同じ間違いを 2 回した | 組み合わせの README の [product の AGENTS.md](bundles/README.md#product-の-agentsmd) |

## product の 1 枚の形

product の repo に `docs/product.md` を作り、次をコピーして埋める。100 行までを目安にする。当たらない性質の問いは、行を書かない。

```md
# <product の名前>

## 前提
- 誰が、何のために使うか:
- いつまで使い、誰が直すか。動かす環境と言語:
- 止まってよい時間と、失ってよい data の量:
- 品質の優先順位 (1 位から 3 位):
- やめるとき、何を消し、使う人に何を返すか:

## 性質
data, external

## 答え (engineering-catalog v0.4.0 の問い、2027-01-15)
| 問い | 答え | 根拠 |
| --- | --- | --- |
| A1 | はい | 上の「前提」 |
| A5 | やらない | 使うのは自分だけで、直して出し直す方が早い。ほかの人が使い始めたら見直す |
| B1 | まだ | #12 |

## 決めたこと (技術の選定は `.github/engineering-catalog.yaml`)
| 決めたこと | 理由 | 捨てた案 |
| --- | --- | --- |

## まだ決めないこと
| 決めていないこと | 何が分かれば決まるか | いつまでに | それまでの形 | きっかけが来ないときの既定 |
| --- | --- | --- | --- | --- |
```

## 出どころ

- [SRE 27 章 Reliable Product Launches](https://sre.google/sre-book/reliable-product-launches/): 問いの重要さを失敗で裏付け、点検表を定期的に見直すこと。
- [SRE 付録 E Launch Coordination Checklist](https://sre.google/sre-book/launch-checklist/): 失敗、監視、守り、出し方を分けて問うこと。
