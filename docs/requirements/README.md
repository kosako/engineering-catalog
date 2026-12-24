# 要求

engineering-catalog が product の repo に求める、合否のある基準。stack (言語や道具) に依らない言葉で書く。どの道具でどう満たすかは
書かず、組み合わせ (ある stack のための部品、template、文書の 1 組) に任せる。

| ID | 要旨 |
| --- | --- |
| [ci.hardened-workflow](ci.hardened-workflow.md) | CI が最小の権限で動き、止まらない job や tag の付け替えで壊れない |
| [deps.update-automation](deps.update-automation.md) | 依存と action の更新が、決めた 1 つの道具で、間を置いて届く |
| [quality.lint-format](quality.lint-format.md) | lint と整形の検査を、手元と CI で同じ設定と同じ版の道具で走らせる |
| [quality.type-check](quality.type-check.md) | 型の検査を CI で走らせ、本体の code をすべて対象にする |
| [testing.ci-test-evidence](testing.ci-test-evidence.md) | CI で test を走らせ、結果を後から確かめられる形で残す |

## 書き方

各要求は、目的、当てはまる repo、満たす条件、確かめ方、外すときの 5 つの節を持つ。

- 条件は「`ci.hardened-workflow` の 3」のように、ID と番号で指す。
- `quality.` と `testing.` の要求は、「確かめ方」の表に「今の状態」の列を持ち、次のどちらかで書く。
  - 部品が満たす: どの組み合わせでも、部品か template が既定で満たす。product が後から変えた所は、「確かめ方」の列のとおりに見る。
  - 組み合わせによる: 部品が満たすとは言い切れない。どう見るかは、組み合わせの側の文書に書く。

要求にするのは、次の 3 つを全部満たす条件だけにする。

- 外したときの被害が大きいか、元に戻せない。
- 合否を、機械、test、記録のどれかで言える。読んで見るしか無い条件は、新しく作らない。
- 当てはまる product を、性質の ID か、repo にあるもので決められる。

## product の性質

どの product に何が当たるかを引くための言葉。ほかの文書は、この ID で指す。
当たるかは「当たる条件」の列だけで決める。右の列は、repo で探すときの手がかりで、見つかっても条件に合わなければ当たらない。
今ある 5 本の要求は、性質でなく repo にあるもので決まり、当てはまるかは各要求の「当てはまる repo」に書く。

| ID | 当たる条件 | repo で探す手がかり |
| --- | --- | --- |
| `data` | 失うと作り直せない data を持つ | migration、DB の接続、利用者が作る file |
| `people` | 自分以外の人の情報を持つか、外へ送る。だれでも読める物も同じ。ただし、だれでも読める物を画面に出すだけで保存しないなら当たらない | 名前、address、投稿、位置、利用者の ID の項目 |
| `network` | product が受け取る所 (URL、bot、mail の受信箱) へ、自分以外の人か、信頼しない相手が network 越しに送れる。自分で選んだ物を取りに行くだけなら当たらない | server の入口、webhook、公開の URL、bot の message か mail を読む code |
| `unattended` | 人が見ていない間に動く | 定期の起動、常駐、queue の worker |
| `external` | 外の service を呼ぶか、取り消せない操作をする | HTTP の client、SDK、送信、削除、支払い |
| `ui` | 自分以外の人が画面で操作する | 画面の code |
| `publish` | ほかの人が入れて使う物を配るか、code を公開する | package の設定、release の workflow、repo の公開範囲 |
| `llm` | product の機能として LLM を呼ぶ | LLM の SDK か CLI の呼び出し、prompt の file |

`people` のうち「公開の物」とは、取った時にだれでも読めた物と、その要約や訳を指す。相手を限った投稿、本人から預かった物、書いた人を評価したり分類したりした結果は入れない。
「公開の物だけ」と書くのは、持つ情報と外へ送る情報のうち、自分以外の人のものが全部、公開の物であるときに限る。
公開の物も数えるのは、保存した後は、いつ消すかを決めるのが product だけになるためである。(判断)

## 確認の種別

何があれば済んだと言えるかを、4 つに分ける。「記録」は、書いて残すものと、やって確かめたことで、
済んだと言える形が違う。どちらも置き場は問わず、Issue、PR、commit message、作業ログにあるものも数える。写すと、片方だけが古くなるためである。(判断)

| 種別 | 済んだと言える形 | 例 |
| --- | --- | --- |
| 機械 | CI か設定の検査が落とす | import の検査が、中心から DB の library を読む行を落とす |
| test | product の test が落ちる。何を渡すと何が起きるかまで書く | 応答しない相手を渡すと、期限で終わる |
| 記録 (書いて残すもの) | 決めたこと、一覧、Issue など、その項目が挙げる物がある | 「まだ決めないこと」の表に、決める期限の行がある |
| 記録 (やって確かめたこと) | 日付と、その項目が挙げる物が全部ある。挙げていなければ、日付、commit、したこと、結果の 4 つが揃った 1 行がある | 2027-01-10 に backup から戻した。1,204 件で、件数も中身も元と一致。12 分 (決めた値は 1 時間)、失った量は 3 時間分 (決めた値は 1 日) |
| review | 読んで見るしか無い。人か、書いた本人でない AI が見る | interface の操作が、使う分だけか |

## 外すときの記録の置き場

- 品質の基準 (`quality.` と `testing.`) を外すときは、product の repo の `.github/engineering-catalog.yaml` に、理由と見直す時期を書く。
- 守りの基準 (`ci.` と `deps.`) を外すときは、repo の file には書かず、手元の記録に置く。守りの抜けを公開しないため。private な
  repo も、公開に切り替えたときに漏れないよう、同じ分け方にする。

### 記録の file の形

```yaml
# engineering-catalog の記録の file (engineering-catalog の docs/requirements/README.md)。
# 使う部品と版は書かない (ci.yml の pin が正本)。exceptions には、品質の基準の例外だけを書く。
schema_version: 1
exceptions:
  - requirement: quality.lint-format
    condition: 4
    decision: defer
    reason: 既存の file の整形を、ほかの変更と別の PR に分けるため
    review_when: 2027-03-31
    issue: 123
```

| 項目 | 中身 |
| --- | --- |
| `schema_version` | この形の版。今は `1` |
| `requirement` | 要求の ID (例: `quality.lint-format`) |
| `condition` | 外す条件の番号 |
| `decision` | 今は `defer` (今はやらず、後でやる) だけ。ほかの値は、要るときに足す |
| `reason` | 外す理由を 1 行で |
| `review_when` | いつ見直すかを 1 行で。日付か、後から読んでも 1 つに決まる出来事で書く。「次の四半期」のようには書かない |
| `issue` | 戻す作業の Issue の番号 (同じ repo の Issue)。`defer` では必ず書く |

- file は product の PR が作り、CI で検査を止める変更と同じ PR で書く。戻したら、その項目を消す。
- 記録した条件は、合格に数えない。当てはまらない条件は、外したことにならないので書かない。
- 同じ file の `selection` には、技術の選定の記録を書く。例外が無く、選定の記録だけが残るときは、`exceptions: []` と書く。
  どちらも無ければ、file を消す。

## 基準を後から当てるとき

1. 今ある誤りは、場所の一覧で外す。一覧は減らすだけで、増やさない。新しい code には、その日から当てる。
2. 条件の丸ごとの見送りは、場所で分けられないときだけ使う。品質の基準なら記録の file に `defer` で残し、守りの基準なら手元の記録に置く。

## 条件を変えるとき

要求の ID と条件の番号は、付け替えない。product の記録や外の道具が、版をまたいで同じ条件を指せるようにするため。

- 新しい条件は、最後の番号の後ろに足す。
- 条件を外すときも、番号の行は残し、`3. (外した: vX.Y.Z) 元の条件の要約` の形で書く。
- 条件は、「満たす条件」の見出しのすぐ後ろに、1 つの番号付きの list で書く。番号は 1 から欠けずに並べる。説明は list の後ろに書く。
- 条件か「当てはまる repo」を変えたら、engineering-catalog の版を上げる。
- ID の頭の語 (`quality.` など) を増やす前に、それを読む道具が対応しているかを確かめる。道具は、知らない語の要求を読み飛ばしうる。
