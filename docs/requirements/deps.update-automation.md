# deps.update-automation

## 目的

依存と GitHub Actions の action の更新が、決まった 1 つの道具で届くこと。新しい release をすぐには取り込まず、乗っ取られた
release が見つかるまでの間を置くこと。

## 当てはまる repo

依存の manifest (例: `pyproject.toml`、`package.json`、`go.mod`) か、GitHub Actions の workflow を持つ repo。

## 満たす条件

1. 更新の道具を 1 つに決め、更新の bot を重ねない。
2. GitHub Actions の action と、その repo の言語の依存を、その道具に見せる。
3. version updates に、7 日の cooldown を付ける。security updates は待たせない。
4. minor と patch の更新は 1 つの PR にまとめ、major は別の PR にする。security updates もまとめる。

version updates は新しい版への更新、security updates は脆弱性を直す更新、cooldown は公開から取り込むまでに置く間のこと。
確かめる間隔は、組み合わせの template の既定に従い、repo ごとに変えてよい。

条件 3 には限界がある。7 日を待つのは、道具が更新の相手に選んだ依存だけになる。その更新と一緒に lock へ入る間接の依存には
効かず、公開されたばかりの版が入りうる。更新の PR では、lock に増えた間接の依存も review で見る。

## 確かめ方

組み合わせの template が置く更新の設定は、最初から条件 3 と 4 を満たす。条件 1 と 2 は repo の全体で決まるので、導入するときにも見る。

| 条件 | 確かめ方 |
| --- | --- |
| 1 | review で見る。導入するときに、別の bot の設定 file が無いかと、別の bot の PR が来ていないかを見る |
| 2 | review で見る。repo にある manifest と、workflow が使う action を挙げ、設定と比べる。導入するときと、言語か置き場を足したときと、更新の設定を変えたときに見る |
| 3 | review で見る。設定を直したときに見る |
| 4 | review で見る。設定を直したときに見る |

## 外すとき

守りの基準なので、public な repo の file には外したことを書かず、手元の記録に置く
([要求の README](README.md#外すときの記録の置き場))。
