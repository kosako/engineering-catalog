# testing.ci-test-evidence

- 層: 全体 (stack に依らない)
- 状態: v0.1.0 で入れる

## 目的

CI で test を走らせ、その結果を後から確かめられる形で残すこと。test が実際には動いていないのに、合格に見えることを防ぐ
こと。

## 当てはまる repo

test のある repo。

## 満たす条件

1. CI で test を走らせ、失敗したら CI を落とす。
2. test の結果を、test ごとの成否と skip が分かる形 (JUnit XML など) で、run の artifact に 14 日残す。失敗した run でも
   残す。
3. test が 0 件なら、合格にしない。
4. test が全部 skip なら、合格にしない。
5. 別の commit の run の結果を、その commit の合格の根拠にしない。

## 確かめ方

| 条件 | 確かめ方 | 今の状態 |
| --- | --- | --- |
| 1 | 組み合わせの部品が、CI で test を走らせる | 部品が満たす |
| 2 | 組み合わせの部品が、結果の file を artifact に残す | 部品が満たす |
| 3 | test の道具が 0 件で失敗するかは、組み合わせごとに書く。どの道具でも、点検 (`checks/ci-evidence/`) が 2 の file を読んで見る | 組み合わせによる |
| 4 | 点検 (`checks/ci-evidence/`) が、2 の file を読んで見る | 今ある検査 |
| 5 | 点検 (`checks/ci-evidence/`) が、run の commit を確かめる | 今ある検査 |

## 外すとき

品質の基準なので、product の repo の file に、理由と見直す時期を書きます
([要求の README](README.md#外すときの記録の置き場))。
