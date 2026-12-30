# 設計を確かめる、本番に出してよいかを確かめる

product の設計を決める前か変える前と、本番に出す前に開く。設計なら「変えるものから引く」、出す前なら「問い」から始める。
どちらも、product が採用した版の tag で読む。まだ採用していなければ、最新の tag で読む。文の終わりの「(見た 2)」と「(判断)」の意味は
[目次](README.md)の頭に、`test` や `記録` の意味は[確認の種別](requirements/README.md#確認の種別)にある。

## 変えるものから引く

当たる行の文書を全部開き、先頭の「守ること」から読む。性質で増える決まりがあるので、答える前に「省く、足す」まで読む。

| 変えるもの | 開く所 |
| --- | --- |
| login、権限、料金の plan による出し分け | [`design.auth-boundary`](guidelines/design.auth-boundary.md)。課金の部品の分け方は [DP-8](principles.md#dp-8) |
| 外の service (決済も) を呼ぶ所、外の相手に届く取り消せない操作、定期の仕事 | [`design.failure-handling`](guidelines/design.failure-handling.md)。外の service なら、相手を 1 つの module に閉じる [`design.boundaries`](guidelines/design.boundaries.md) と、merge の前に本物を呼ぶ [`testing.real-conditions`](guidelines/testing.real-conditions.md) も |
| module の分け方、依存の向き、設定 | [`design.boundaries`](guidelines/design.boundaries.md) |
| data の置き場と形、消し方 | [`data.lifecycle`](guidelines/data.lifecycle.md)。置き場を選ぶなら、[技術の表](technologies/README.md#表)と、`design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| 替えにくい技術を足す | [技術の表](technologies/README.md)。無ければ [DP-1](principles.md#dp-1) と、`design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| LLM を呼ぶ機能 | [`llm.product`](guidelines/llm.product.md) |
| 知らない人が送れる入口 (URL、webhook、bot、mail)、鍵 | [`security.product`](guidelines/security.product.md) |
| 画面、command の使い勝手 | [`product.experience`](guidelines/product.experience.md) |
| 出し方、動かす場所 | [`ops.running`](guidelines/ops.running.md)。場所を選ぶなら、`design.boundaries` の[役割の表](guidelines/design.boundaries.md#役割の表) |
| どれでもない | [DP-1](principles.md#dp-1) の問い (後から変えにくいか) だけを当てる |

## 設計を確かめたときの答え

次のどれかで答える。文書に無いことは「ここでは決めない」と答え、一般論で埋めない。
変えにくい決定なら、product の `docs/product.md` の「決めたこと」か「まだ決めないこと」に 1 行足す。
技術の選定だけは、[選定の記録](technologies/README.md#選定の記録の形)に書く。`docs/product.md` が無ければ、[下の見本](#product-の-1-枚の形)から作る。

| 答え | 書くこと |
| --- | --- |
| 合う | 根拠の ID。例: `DP-9`、`data.lifecycle` の「戻す」 |
| 合わない | ID と、合わせるために最小で変える所を 1 つ |
| ここでは決めない | product が決めることと、決めるきっかけ。code の書き方なら、[agent-tools との境目](README.md#agent-tools-との境目)を案内する |

## 問い

最初に本番で動かす前と、性質が 1 つ増えたときに答える。何も無ければ年 1 回、答え直す。(判断)

1. product に `docs/product.md` が無ければ、先に[下の見本](#product-の-1-枚の形)から作る。同じ中身の文書 (企画書や ADR) があれば、写さずに link を書く。link の先にある物も、`docs/product.md` にあると数える。
2. [product の性質](requirements/README.md#product-の性質)の表で、当たる性質を選ぶ。決める環境と、数える機能は、そこの決まりで選び、問いの答えと、指針の「省く、足す」も、同じ環境と機能で決める。その環境の名前と、当たるかで迷った性質の理由を書く。
3. A の 9 問と、当たる性質の 2 問ずつに、次の 4 つのどれかで答え、`docs/product.md` に書く。

| 答え | 選ぶとき | 添えるもの |
| --- | --- | --- |
| はい | 問いが聞くことを全部満たし、それを示す「根拠に見せるもの」が全部ある | 根拠の場所 |
| まだ | 1 つでも足りない。足りない分だけを、しないと決めたときも同じ | 足りない物。直すと決めたら Issue を立て、番号も書く |
| やらない | 当たるが、問いの全体をしないと決めた | 理由と、見直すきっかけ |
| 当てはまらない | 聞かれた物が、product に無い。一部を外す決まりで全部が外れ、代わりに見せる物も無いときも同じ | 何が無いか。例えば、A6 なら設定、H1 なら配る物 |

どの問いにも、次の決まりが当たる。[問いごとの決まり](#問いごとの決まり)に行のある問いは、その行も読む。

- 合否は、問いの文と「根拠に見せるもの」だけで決める。答える人によって線が変わらないようにするためである。(判断) 記録があっても、中身が不合格なら「まだ」にする。
- 「引く先」は、作り方を知りたいときと、外してよいかを見るときに読む。
- test と、やって確かめる記録は、同じ物がいくつもあれば、壊れると一番困る 1 つにあればよい。どれで見たかを書く。全部にそろうまで待つと、答えが出ないためである。(判断) 「ごと」と書いた行は、test も記録も全部で見る。
- 記録の置き場は問わない。やって確かめた記録には、日付も要る ([確認の種別](requirements/README.md#確認の種別))。公開できない所にあるなら、「手元の記録」と日付だけを書く。まだ本番に出していない版か、本番で無効にしてある機能なら、本番と同じ作り方の検証用の環境で取った記録も数える。(判断)
- 出してよいかは、product の人が決める。「まだ」を残して出すなら、その理由を 1 行書く。点数は付けない。

聞かれた物の一部を外してよいのは、次の 2 つのときだけである。残りで答え、外した部分と理由を 1 行書く。書く所は、[守りの答え](#守りの答え)の決まりに従う。
直しようのない「まだ」に、直すべき「まだ」が埋もれないようにするためである。(判断)

1. その物が product に無い。無いと見た code か設定の場所も書く。備えや test が無いことと、数える機能を無効にしてあることは、これに数えない。
2. 引く先の指針の「守ること」か「省く」に、その場合は省いてよいか、別の形でよいと書いてある。別の形があれば、代わりにそれを見せる。省ける条件が書いてある物は、product に無いように見えても、1 でなくその条件で決める。条件に合わなければ外さない。

| 番号 | 問い | 根拠に見せるもの | 引く先 |
| --- | --- | --- | --- |
| A1 | 誰が何のために使い、止まると何が困り、やめるときに何を消して何を返すか | 記録: `docs/product.md` の「前提」の 5 行。使う人の行から、配り方と慣れが分かる。分からない行は「まだ決めないこと」にある | [`product.experience`](guidelines/product.experience.md#1-枚に書く) |
| A2 | 変更は、lint、型、test、CI の守りを通ってから入るか | 機械: 直近の merge の head の commit で、merge の前に成功した CI の run と、必須の check の設定 (使えない repo では run だけ)。review: workflow と更新の設定が、各要求の「確かめ方」に合う。記録の file で見送った条件は「まだ」にする | 要求 [`quality.lint-format`](requirements/quality.lint-format.md)、[`quality.type-check`](requirements/quality.type-check.md)、[`testing.ci-test-evidence`](requirements/testing.ci-test-evidence.md)、[`ci.hardened-workflow`](requirements/ci.hardened-workflow.md)、[`deps.update-automation`](requirements/deps.update-automation.md)。test の書き方は [`testing.writing-tests`](guidelines/testing.writing-tests.md) |
| A3 | 同じ commit から、別の machine で同じものを作れるか | 機械: lock と言語の版の file があり、CI が同じ command で通る。review: 本番で動くのが、この commit から作る container なら、土台の image (build だけに使う段の物も) を digest で決め、中で使う言語の依存を lock のとおりに入れている。container で見るのはこの 2 つだけで、作れたことは A4 で見る | [組み合わせの約束](bundles/README.md#組み合わせの約束)。container は [`ops.running`](guidelines/ops.running.md#出す戻す) |
| A4 | 本番と同じ作り方、同じ条件で 1 回動かしたか | 記録: 動かした日、commit、起動の command、見た範囲と見ていない範囲。もう本番で毎日動いているなら、動いている版と、成功した日でよい。どちらも、作り方、起動の仕方、中で使う道具、DB の形のどれかを最後に変えた後のものにする | [`testing.real-conditions`](guidelines/testing.real-conditions.md#起動の環境) |
| A5 | 1 つ前の版に戻したことがあるか。戻せない版では、代わりに何をするか | 記録: 戻した日、かかった時間、戻した先の版か commit。試しに戻したものも数える。戻せない版があれば、代わりにすること | [`ops.running`](guidelines/ops.running.md#出す戻す) |
| A6 | 設定を間違えたとき、書き込む前に止まるか | test: 必須の項目が無い、値の誤り、知らない名前、無い file を 1 つずつ渡すと、DB と file を変えずに止まる | [`design.boundaries`](guidelines/design.boundaries.md#設定と起動) |
| A7 | 鍵が漏れたら、どの順で替えるか。本番に触れる account は多要素認証か | 記録: 失効させ、漏れた道を塞ぎ、その後で新しい鍵を置く手順。鍵を 1 回替えた日と、新しい鍵で動いたこと。account は、多要素認証だと人が見た日 | `security.product` の[漏れと脆弱性](guidelines/security.product.md#漏れと脆弱性)と[鍵と account](guidelines/security.product.md#鍵と-account) |
| A8 | 失敗した理由が後から分かり、その記録に鍵や私的な中身が無いか | test: 鍵と本文に目印の文字列を入れ、想定した失敗と、想定していない例外を 1 つずつ起こすと、失敗した所と理由の区分が残る。目印は、log にも、保存される標準出力と標準エラー出力にも出ない | [`ops.running`](guidelines/ops.running.md#log-に出すもの) |
| A9 | 変えにくいのに決めていないことに、5 つの欄が全部あるか。期日を過ぎたものは無いか | 記録: どの行も 5 欄が埋まり、期日を過ぎていない「まだ決めないこと」の表。1 つも無ければ「無し」と書いた 1 行 | [`design.boundaries`](guidelines/design.boundaries.md#決めたことと決めていないこと) |
| B1 `data` | backup から、本番とは別の DB か directory に戻し、中身を照合したか | 記録: 戻した日、table か file の種類ごとの件数と、作り直せない物の中身が、backup を取った時点の元と一致したこと、かかった時間と失った量。時間も量も、決めた値に収まっている | [`data.lifecycle`](guidelines/data.lifecycle.md#戻す) |
| B2 `data` | data の形 (schema) を 1 つ前の番号から上げられ、code が動けない番号なら、書く前に止まるか | test: 1 つ前の番号の data から上がる。動けない番号では、何も書かずに止まる。起動のときに自動で上げる product では、code より新しい番号で試す | [`data.lifecycle`](guidelines/data.lifecycle.md#変える) |
| C1 `people` | 何を、何のために、いつまで持ち、どこへ送り、どう消すか | 記録: data の種類ごとに、目的、置き場、渡す先、いつ何が消すかを書いた表。自分以外の人の情報が入る操作の記録 (監査の記録) は、「期限なし」にしていない。公開の物なら、元が消えたときの扱いも書く。test: 期限を過ぎた行が、コピーと索引と派生からも消える。表で別の行にした派生は、その行の期限で消える | [`data.lifecycle`](guidelines/data.lifecycle.md#消す) |
| C2 `people` | 漏れたとき、誰に、何を、いつまでに知らせるか | 記録: 知らせる相手、中身、期限と、調べた日。公開の物だけで、相手が無ければ、「無い」と、調べた日 | [`security.product`](guidelines/security.product.md#漏れと脆弱性) |
| D1 `network` | どの入口を誰が通れるかを、受け取る側で毎回見ているか | test: 入口ごとに、通してよい人は通り、ほかの人の送った物は、断られるか捨てられる。自分以外も使うなら、data の ID を受ける入口では他人の data の ID を、変更する入口では読むだけの人も渡し、断られる | [`security.product`](guidelines/security.product.md#公開する入口)、[`design.auth-boundary`](guidelines/design.auth-boundary.md) |
| D2 `network` | 守る物、入口、越えられたら困る境目を書いたか | 記録: 4 つの答え、守る物、入口とそこに届く人、境目、書いた日がある 1 枚 | [`security.product`](guidelines/security.product.md#脅威を-1-枚に書く) |
| E1 `unattended` | 期限までに成功しなかったことを、その仕事が止まっても動く仕組みが知らせるか | 記録: 仕事をわざと止めるか、実際に止まって、知らせが届いた日 | [`ops.running`](guidelines/ops.running.md#気づく) |
| E2 `unattended` | 二重に起動したときと、途中で止まった後に起こし直したときに、決めたとおりの結果になるか | test: 同じ仕事を 2 つ同時に起こすと、結果が 1 回分になる。process を途中で止めて起こし直すと、手元の結果は 1 回分になる。送ったか分からない操作は、送り直してよいと決めたものだけを送り直し、ほかは「分からない」が残って、送った回数が増えない | [`design.failure-handling`](guidelines/design.failure-handling.md#二重と取りこぼし) |
| F1 `external` | 期限 (1 回と全体)、回数、費用に上限があるか | test: 応答しない相手を渡すと、決めた所で終わる。使った分だけ払う相手がいれば、その中の 1 つは、費用の上限で送らなくなる | [`design.failure-handling`](guidelines/design.failure-handling.md#期限と上限) |
| F2 `external` | 外の相手に届く、取り消せない操作 (送信、支払い、外の service にある物の削除) は、2 回届くのと届かないのと、どちらを許すかを決めたか。product が data を置く所 (DB、file、借りた bucket など) の中だけで終わる削除は数えない | 記録: 操作ごとに、決めた 1 行。test: 2 回呼ぶと、決めたとおりになる | [`design.failure-handling`](guidelines/design.failure-handling.md#二重と取りこぼし) |
| G1 `ui` | 主な作業を、keyboard だけ、文字 200%、読み上げで終えられるか | 記録: 試した版と、作業ごとに、3 通りとも最後まで終えた結果 | [`product.experience`](guidelines/product.experience.md#誰でも使えること) |
| G2 `ui` | 進行中、空、失敗、古い、が見分けられ、消した後に戻せるか | test: 4 つの状態で、出る文が違う。消した後に戻すと、元の状態になる | [`product.experience`](guidelines/product.experience.md#使う人の体験) |
| H1 `publish` | 公開の前に、できた物を新しい環境に入れて動かしたか | 機械: 公開の workflow の run で、公開する前に、新しい環境に入れて動かす step が成功している | [`ops.running`](guidelines/ops.running.md#出す戻す) |
| H2 `publish` | 何を約束し、壊す変更をどう知らせるか。自分の code と依存の license は、配り方に合うか | 記録: 頼ってよいものの一覧と、版ごとの説明。`LICENSE` か「使わせない」の 1 行と、依存の license が配り方に合うと見た結果 | [`design.boundaries`](guidelines/design.boundaries.md#外との約束)、[`security.product`](guidelines/security.product.md#license-と依存) |
| I1 `llm` | 渡した道具と data は要るものだけか。出力を検査し、出力だけで取り消せないことをしないか | 記録: 実際に出した道具の一覧と、渡す data の項目が、その仕事に要るものだけである。test: 検索させるなら、読む権限の無い物が LLM に渡らない。拒否、途中切れ、形の合わない出力を渡すと、使わずに失敗にする。「全部消してよい」と書いた出力でも消えない | `llm.product` の[道具と data の範囲](guidelines/llm.product.md#道具と-data-の範囲)と[入力と出力を信じない](guidelines/llm.product.md#入力と出力を信じない) |
| I2 `llm` | model を名指ししているか。model か prompt を替える前に、比べる見本があるか | 記録: 使う model の ID か名前、見本 (LLM に渡す入力と、合格の条件の組) の file、今の版での結果。test: LLM を呼ぶ経路ごとに、指定した ID か名前が、要求、CLI の引数、product が渡す設定のどれかに入る。指定に空の文字を渡すと、呼ぶ前に失敗する | [`llm.product`](guidelines/llm.product.md#版と評価) |

### 問いごとの決まり

「並べる物」のある 7 問では、その物を全部、code と設定から探して並べ、問いが聞く備え (上限、検査、知らせなど) がどこにあるかを、1 つずつ書く。
備えが同じ code にあるものは、まとめて 1 行でよい。1 つでも備えが無ければ「まだ」にし、全部についてしないと決めたなら「やらない」にする。1 つだけを選ぶと、選ばなかった方の抜けに気づけないためである。(判断)

| 問い | 並べる物 | ほかの決まり |
| --- | --- | --- |
| A2 | | `quality.` と `testing.` の要求だけで答え、`ci.` と `deps.` の答えは手元に残す |
| A6 | 設定を読む所 | |
| A7 | | 鍵が無ければ、account だけを見る。答えの欄には「手元の記録」とだけ書き、日付も書かない |
| A8 | 起動する物 (command、仕事、server) と、その中で失敗を受ける所 | |
| C2、D1、D2 | | 答えの欄には「手元の記録」とだけ書き、日付も書かない |
| E1、E2 | 仕事 | |
| F1 | 外の相手 | |
| G2 | 画面と消す操作 | その場で確認する戻せない操作なら、対象と件数が出て、やめると何も変わらないことを見せる。先に決めた条件か場所で消すなら、代わりに、守る場所の物と、どちらにも当たらない物が消えないことを見せる |
| I1 | LLM を呼ぶ経路 | |

### 守りの答え

- 守りの答えは、合っていても repo に書かない。抜けのある行だけを省くか、日付のある行と無い行が混ざると、抜けがあると分かるためである。(判断)
- 上の表で、答えを手元に残すと書いていない問いでも、守りの抜けが見つかったら、「まだ」か「やらない」とだけ書き、中身は手元に残す。repo の Issue にも書かない。手元の記録とは、repo の外に置く、公開しない文書のこと。private な repo でも同じにする ([外すときの記録の置き場](requirements/README.md#外すときの記録の置き場))。

## 出した後のきっかけ

| きっかけ | 開く所 |
| --- | --- |
| data が消えた、版を戻した、使う人が先に気づいた、同じ失敗が 2 回起きた | `ops.running` の[障害のとき](guidelines/ops.running.md#障害のとき) |
| 自分以外が毎日使い始めた、使う人の層が変わった | `ops.running` の[目標と費用](guidelines/ops.running.md#目標と費用)、`product.experience` の[1 枚に書く](guidelines/product.experience.md#1-枚に書く)と[機能とデザインを見直す](guidelines/product.experience.md#機能とデザインを見直す) |
| 性質が 1 つ増えた | 上の[問い](#問い)のうち、その性質の 2 問 |
| 脆弱性の知らせが来た、鍵が漏れた | `security.product` の[漏れと脆弱性](guidelines/security.product.md#漏れと脆弱性) |
| 外の service か model が終わる、替えたい | `design.boundaries` の[替える、やめる](guidelines/design.boundaries.md#替えるやめる)、`llm.product` の[版と評価](guidelines/llm.product.md#版と評価) |
| 費用か処理の時間が、見込みの 2 倍になった | `ops.running` の[目標と費用](guidelines/ops.running.md#目標と費用) |
| 向きに反する import が増えた、同じ所を続けて直した | `design.boundaries` の[向き](guidelines/design.boundaries.md#向き)、`testing.writing-tests` の[今ある code を変える前](guidelines/testing.writing-tests.md#今ある-code-を変える前) |
| 外との約束を壊す変更をする、機能か service をやめる | `design.boundaries` の[外との約束](guidelines/design.boundaries.md#外との約束)と[替える、やめる](guidelines/design.boundaries.md#替えるやめる) |
| 「まだ決めないこと」のきっかけが来た | `design.boundaries` の[決めたことと決めていないこと](guidelines/design.boundaries.md#決めたことと決めていないこと) |
| Flaky な test が出た、CI が待てないほど遅い | `testing.writing-tests` の[Flaky な test と、測るもの](guidelines/testing.writing-tests.md#flaky-な-test-と測るもの)。遅いときは[どの test をどれだけ書くか](guidelines/testing.writing-tests.md#どの-test-をどれだけ書くか)も |
| agent が同じ間違いを 2 回した | 組み合わせの README の [product の AGENTS.md](bundles/README.md#product-の-agentsmd) |

## product の 1 枚の形

product の repo に `docs/product.md` を作り、次をコピーして埋める。100 行までを目安にする。当たらない性質の問いは、行を書かない。

```md
# <product の名前>

## 前提
- 誰が、何のために使うか。広く配るか決まった顧客か、慣れた人か初めての人か:
- いつまで使い、誰が直すか。動かす環境と言語:
- 止まってよい時間と、失ってよい data の量:
- 品質の優先順位 (1 位から 3 位):
- やめるとき、何を消し、使う人に何を返すか:

## 性質 (本番の環境)
data, external
- 迷ったもの: `ui` は当たらない。画面を使うのは自分だけ

## 答え (engineering-catalog v0.4.1 の問い、2027-01-15)
| 問い | 答え | 根拠 |
| --- | --- | --- |
| A2 | まだ | `quality.` と `testing.` では、型の検査だけを見送り中 (#9)。`ci.` と `deps.` は手元の記録 |
| A5 | はい | 2027-01-12 に 1 つ前の `v1.3.0` へ戻した。5 分 (#11 のコメント) |
| A7 | 手元の記録 | |
| B1 | まだ | 2027-01-10 に戻し、table ごとの件数と中身は一致した。かかった時間を測っていない |
| F1 | はい | 相手は 2 つ。期限 (1 回と全体) と回数の上限は、天気の API が `weather.py`、mail の service が `mail.py`。test は `test_mail.py` で、mail を見た。使った分だけ払う相手は無い |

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
