# ci.hardened-workflow

- 層: 全体 (stack に依らない)
- 状態: v0.1.0 で入れる

## 目的

CI の workflow が最小の権限で動き、止まらなくなった job や、外部の action の tag の付け替えで壊れないこと。

## 当てはまる repo

GitHub Actions で CI を動かす repo。

## 満たす条件

1. workflow の既定の権限を `contents: read` だけにする。広い権限が要る job だけで、job の単位で足す。
2. checkout は credential を残さない (`persist-credentials: false`)。
3. 外部の action と reusable workflow は、40 桁の commit SHA で pin し、版を comment に書く
   (例: `actions/checkout@<SHA> # v7.0.1`)。
4. どの job にも `timeout-minutes` を書く。
5. `pull_request` で動く workflow は、`concurrency` で同じ PR の古い run を取り消す。
6. public な repo では、self-hosted runner を使わない。

## 確かめ方

| 条件 | 確かめ方 | 今の状態 |
| --- | --- | --- |
| 1 | 組み合わせの template の `ci.yml` が、既定で満たす。product で足した job は review で見る | 部品が満たす |
| 2 | 組み合わせの template の `ci.yml` が、既定で満たす | 部品が満たす |
| 3 | engineering-catalog の CI で、zizmor の監査 (`unpinned-uses` と `ref-version-mismatch`) が、この repo の workflow、部品の中、template が描く `ci.yml` を見る (#4)。版の comment が無いことと、product で足した action は review で見る | 部品が満たす |
| 4 | agent-tools の `personal-ci-check` の規則 `timeout-missing` | 今ある検査 |
| 5 | agent-tools の `personal-ci-check` の規則 `concurrency-missing` が、`concurrency` の有無を見る。同じ PR の古い run を取り消す設定 (`cancel-in-progress`) かは、review で見る | 今ある検査 (有無だけ) |
| 6 | review で見る。agent-tools の `personal-ci-runner` (private な repo の CI を手元で走らせる) は、public な repo には runner を登録しない | まだ無い |

## 外すとき

守りの基準なので、public な repo の file には外したことを書かず、手元の記録に置きます
([要求の README](README.md#外すときの記録の置き場))。
