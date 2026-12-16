# 要求

engineering-catalog が product の repo に求める基準です。stack (言語や道具) に依らない言葉で書きます。
stack ごとに、どの部品でどう満たすかは [組み合わせ (bundle)](../bundles/) に書きます。

| ID | 要旨 |
| --- | --- |
| [ci.hardened-workflow](ci.hardened-workflow.md) | CI が最小の権限で動き、止まらない job や tag の付け替えで壊れない |
| [deps.update-automation](deps.update-automation.md) | 依存と action の更新が、決まった道具で、間を置いて届く |
| [quality.lint-format](quality.lint-format.md) | lint を、手元と CI で同じ設定と同じ版の道具で走らせる |
| [quality.type-check](quality.type-check.md) | 型の検査を CI で走らせ、本体の code をすべて対象にする |
| [testing.ci-test-evidence](testing.ci-test-evidence.md) | CI で test を走らせ、結果を後から確かめられる形で残す |

## 書き方

各要求は、次の節を持ちます。

- 目的
- 当てはまる repo
- 満たす条件: 番号を振ります。部品や点検からは「`ci.hardened-workflow` の 3」のように番号で指します。
- 確かめ方: 条件ごとに、今の状態を次のどれかで書きます。
  - 今ある検査: 今ある道具 (agent-tools の検査や、この repo の点検 `checks/ci-evidence/` など) で確かめている。検査が条件の一部しか見ないときは、残りを
    どう見るかも書く。
  - 部品が満たす: repo にある組み合わせの部品か template が、既定で満たす。
  - 部品で満たす予定: 組み合わせの部品か template が満たす予定で、まだ repo に無い。作る Issue を書く。部品が入ったら
    「部品が満たす」に直す。
  - 組み合わせによる: 満たし方が stack (道具) で違う。どう満たすかは、各組み合わせの文書に書く。
  - まだ無い: 機械で確かめる仕組みがまだ無く、review で見る。後で作るものは、どこで作るかを書く。
- 外すとき: その条件を repo が外すときの記録の置き場。

## 外すときの記録の置き場

- 品質の基準 (lint、format、型の検査、test) を外すときは、product の repo の `.github/engineering-catalog.yaml` に、理由と見直す
  時期を書きます。形は下の「記録の file の形」にあります。
- 守りの基準 (CI の権限、pin、更新の道具) を外すときは、public な repo の file には書かず、手元の記録に置きます。守りの
  抜けを公開しないためです。private な repo も、公開に切り替えたときに漏れないよう、同じ分け方にします。

### 記録の file の形

```yaml
# engineering-catalog の記録の file (engineering-catalog の docs/requirements/README.md)。
# 使う部品と版は書かない (ci.yml と .copier-answers.yml が正本)。exceptions には、品質の基準の例外だけを書く。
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
| `requirement` | 要求の ID。この directory の file の名前から `.md` を除いたもの (例: `quality.lint-format`) |
| `condition` | 外す条件の番号 (要求の文書の「満たす条件」の番号) |
| `decision` | 今は `defer` (今はやらず、後でやる) だけ。ほかの値は、要るときに足す |
| `reason` | 外す理由を 1 行で |
| `review_when` | いつ見直すかを 1 行で。日付か、後から読んでも 1 つに決まる出来事で書く (「次の四半期」のように、読む時期で指す先が変わる書き方はしない) |
| `issue` | 戻す作業の Issue の番号 (同じ repo の Issue)。`defer` では必ず書く |

- 最初の例外が出たときか、選定の記録を書くときに作ります。例外が無くなったら、その項目を消します。
- 同じ file の `selection` に、技術の選定の記録を書きます。形は
  [技術の項目の README](../technologies/README.md#選定の記録の形) にあります。点検は `selection` を読みません。
- 例外が 1 つも残らず、選定の記録も無ければ、file も消します。選定の記録があるときは、`exceptions: []` と書いて
  file を残します。
- template では配りません。product の PR が書きます。Copier の管理の外なので、`copier update` で競合しません。
- 使う部品と版は書きません。同じことを 2 か所に書くと、道具が直す側とずれるためです。
- CI の動きの変更と合わせて書きます。組み合わせが外し方を持つときは、それに従います (例: python-uv では、質問
  `format_check` か `type_check` の答えを false にする。[組み合わせの文書](../bundles/python-uv.md#検査を見送る))。
- 記録した条件は、合格に数えません。点検 (`checks/ci-evidence/`) が、CI の動きと記録の食い違い (記録の無い見送り、見送っていない
  記録) も知らせます。

## 条件を変えるとき

要求の条件を変えたら、engineering-catalog の版を上げます。条件が変わらない文章の直し (誤字や説明の足し) では、版を
上げません。上げ方は [README の「版」](../../README.md#版) にあります。

条件は、「満たす条件」の節の見出しのすぐ後ろに、1 つの番号付きの list で書きます。点検 (`checks/ci-evidence/`) は、この
番号を engineering-catalog の tag ごとに読み、採用した版の基準と最新の版の基準を分けて出します。そのため、次の決まりを
守ります。

- 条件の行は、行の頭から、半角の数字、点、空白、文の順に書きます (`1. 条件`)。番号の頭に 0 を付けません。条件の文には、
  英数字、ひらがな、カタカナ、漢字を 1 文字以上含めます。
- 節に置けるのは、番号付きの list 1 つと、その後ろの説明の段落だけです。条件の文と段落には、ふつうの文と行の中の
  code だけを書きます。HTML、引用、入れ子の list、箇条書き、code block、小見出し、画像は置きません。
- 番号の形で始まる文 (全角の数字や escape したものを含む) を、段落や条件の続きに置きません。
- 文書は、CommonMark の parser (markdown-it-py) で読みます。決まりに合わない書き方は、読まずに止めます。
- 条件の番号は付け替えません。付け替えると、記録の file の `condition` が、版をまたいで別の条件を指してしまいます。
- 新しい条件は、最後の番号の後ろに足します。
- 条件を外すときも、番号の行は残し、`3. (外した: v0.5.0) 元の条件の要約` の形で書きます。
- この形と、「満たす条件」の節が 1 つだけあり、番号が 1 から欠けずに並ぶことは、engineering-catalog の CI
  (`self-check`) が確かめます。
