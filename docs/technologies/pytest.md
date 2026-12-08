# pytest

**pytest**

- 分け方: code の書き方 (test の書き方)
- 見た数: 2
- 推奨度: 第一候補
- 使う場面: Python の product の test。小さい関数の test から、file や DB を使う test まで、同じ書き方で書く。
- 選ぶ理由: Python の test の道具の中で、利用者が多く、開発が活発で、対応する道具が多い (`DP-2`)。
  関数と素の `assert` で書け、一時の directory や差し替えの仕組みが、plugin を足さずに揃う。
  組み合わせ [python-uv](../bundles/python-uv.md) の部品が、pytest を走らせ、結果を残す。
- 避ける場面: test の道具を足したくない、小さい script の test。標準 library の unittest で足りる。
- なりやすい構造: DB などの資源の用意は fixture に、場合分けは parametrize に寄り、ほとんどの test の file が
  pytest の書き方に依る。全部の test に効く準備 (外への通信を止める守りなど) が `conftest.py` に集まり、
  test の本文からは見えない。差し替えが手軽なので、test が code の内側の名前に結び付きやすい。
- 替えるときの手間: fixture、parametrize、差し替えを使う test を、書き直す。test の量は、code より多くなりやすい。
  CI の側は、走らせる command と、結果の file の出し方の置き換えで済む。
