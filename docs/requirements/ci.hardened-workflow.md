# ci.hardened-workflow

## 目的

CI の workflow が最小の権限で動き、止まらなくなった job や、外部の action の tag の付け替えで壊れないこと。

## 当てはまる repo

GitHub Actions で CI を動かす repo。条件は GitHub Actions の言葉で書いてあり、ほかの CI の repo には、そのままでは当てはまらない。

## 満たす条件

1. workflow の既定の権限を `contents: read` だけにする。広い権限が要る job だけで、job の単位で足す。
2. checkout は credential を残さない (`persist-credentials: false`)。
3. 外部の action と reusable workflow は、40 桁の commit SHA で pin し、版を comment に書く
   (例: `actions/checkout@<SHA> # v7.0.1`)。
4. どの job にも `timeout-minutes` を書く。
5. `pull_request` で動く workflow は、`concurrency` で同じ PR の古い run を取り消す。
6. public な repo では、self-hosted runner を使わない。

条件 4 の上限は、普段かかる時間の 2 倍ほどを目安にする。上限に近づいたら、上げる前に、遅くなった理由を見る。

## 確かめ方

組み合わせの template が置いた `ci.yml` は、最初から条件を満たす。その後は product の file なので、直した所と足した job を、
次のように見る。

| 条件 | 確かめ方 |
| --- | --- |
| 1 | review で見る |
| 2 | review で見る |
| 3 | 版の comment が無いことと、product で足した action は review で見る。CI の設定を読む検査を product で走らせるなら、pin の形と、版の comment の食い違いはその検査で見る |
| 4 | review で見る。CI の設定を読む検査を product で走らせるなら、その検査で見る |
| 5 | review で見る。CI の設定を読む検査を product で走らせるなら、`concurrency` の有無はその検査で見る。古い run を取り消す設定 (`cancel-in-progress`) かは review で見る |
| 6 | review で見る。repo の公開範囲を変えるときにも見る |

## 外すとき

守りの基準なので、public な repo の file には外したことを書かず、手元の記録に置く
([要求の README](README.md#外すときの記録の置き場))。
