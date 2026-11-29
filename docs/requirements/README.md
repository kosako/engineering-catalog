# 要求

engineering-catalog が product の repo に求める基準です。stack (言語や道具) に依らない言葉で書きます。
stack ごとに、どの部品でどう満たすかは [組み合わせ (bundle)](../bundles/) に書きます。

| ID | 要旨 |
| --- | --- |
| [ci.hardened-workflow](ci.hardened-workflow.md) | CI が最小の権限で動き、止まらない job や tag の付け替えで壊れない |
| [deps.update-automation](deps.update-automation.md) | 依存と action の更新が、決まった道具で、間を置いて届く |
| [quality.lint-format](quality.lint-format.md) | lint を、手元と CI で同じ設定と同じ版の道具で走らせる |
| [testing.ci-test-evidence](testing.ci-test-evidence.md) | CI で test を走らせ、結果を後から確かめられる形で残す |

## 書き方

各要求は、次の節を持ちます。

- 目的
- 当てはまる repo
- 満たす条件: 番号を振ります。部品や点検からは「`ci.hardened-workflow` の 3」のように番号で指します。
- 確かめ方: 条件ごとに、今の状態を次のどれかで書きます。
  - 今ある検査: 今ある道具 (agent-tools の検査など) で確かめている。検査が条件の一部しか見ないときは、残りを
    どう見るかも書く。
  - 部品が満たす: repo にある組み合わせの部品か template が、既定で満たす。
  - 部品で満たす予定: 組み合わせの部品か template が満たす予定で、まだ repo に無い。作る Issue を書く。部品が入ったら
    「部品が満たす」に直す。
  - 組み合わせによる: 満たし方が stack (道具) で違う。どう満たすかは、各組み合わせの文書に書く。
  - まだ無い: 機械で確かめる仕組みがまだ無く、review で見る。後で作るものは、どこで作るかを書く。
- 外すとき: その条件を repo が外すときの記録の置き場。

## 外すときの記録の置き場

- 品質の基準 (lint、format、test) を外すときは、product の repo の file に、理由と見直す時期を書きます。この file は
  PoC の段 5 で作ります。
- 守りの基準 (CI の権限、pin、更新の道具) を外すときは、public な repo の file には書かず、手元の記録に置きます。守りの
  抜けを公開しないためです。private な repo も、公開に切り替えたときに漏れないよう、同じ分け方にします。

## 条件を変えるとき

要求の条件を変えたら、engineering-catalog の版を上げます。条件が変わらない文章の直し (誤字や説明の足し) では、版を
上げません。上げ方は [README の「版」](../../README.md#版) にあります。
