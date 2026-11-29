# deps.update-automation

- 層: 全体 (stack に依らない)
- 状態: v0.1.0 で入れる

## 目的

依存と GitHub Actions の action の更新が、決まった 1 つの道具で届くこと。新しい release をすぐには取り込まず、乗っ取られた
release が見つかるまでの間を置くこと。

## 当てはまる repo

依存の manifest (例: `pyproject.toml`、`package.json`、`go.mod`) か、GitHub Actions の workflow を持つ repo。

## 満たす条件

1. 更新の道具は Dependabot だけにする。更新の bot を増やさない。
2. `github-actions` と、その repo の言語の依存 (例: uv、npm、gomod) を、Dependabot に見せる。
3. version updates に、7 日の cooldown を付ける。security updates は待たせない。
4. minor と patch の更新は 1 つの PR にまとめ、major は別の PR にする。security updates もまとめる。

確かめる間隔 (`schedule.interval`) は、組み合わせの template の既定に従い、repo ごとに変えてよいものとします。

## 確かめ方

| 条件 | 確かめ方 | 今の状態 |
| --- | --- | --- |
| 1 | review で見る。PR の review の振り分けと pin の検査 (agent-tools) は、Dependabot の PR を前提にしている | まだ無い |
| 2 | 組み合わせの template の `dependabot.yml` が、既定で満たす。agent-tools の `personal-repo-baseline` は、`dependabot.yml` があることだけを見る | 部品で満たす予定 (#7) |
| 3 | 組み合わせの template の `dependabot.yml` が、既定で満たす | 部品で満たす予定 (#7) |
| 4 | 組み合わせの template の `dependabot.yml` が、既定で満たす | 部品で満たす予定 (#7) |

## 外すとき

守りの基準なので、public な repo の file には外したことを書かず、手元の記録に置きます
([要求の README](README.md#外すときの記録の置き場))。
