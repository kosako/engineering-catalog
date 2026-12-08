# python

**Python**

- 分け方: 言語
- 見た数: 2
- 推奨度: 選択可
- 使う場面: 比較的小さい product。手元の machine で動かす、データの加工、batch、CLI、外の API を呼ぶ処理に合う。
- 選ぶ理由: 利用者が多く、開発が活発で、library の対応が多い (`DP-2`)。標準 library で書ける範囲が広く、
  足す依存を少なくできる。組み合わせ [python-uv](../bundles/python-uv.md) の部品と template を、そのまま使える。
- 避ける場面: 画面の表示が中心の product。長く使い続ける product や、しっかり作り込む product。
  runtime を入れずに、1 つの file で配りたい道具。計算の重い処理が中心の product。
- なりやすい構造: 1 つの package の直下と、1 段下の package に、module が浅く並ぶ。package の境界は、
  道具を足さない限り守られず、下の package と直下の module が、互いに依る所ができる。処理は同期が中心になる。
  入口は CLI の 1 つにまとまる。型は書けるが、検査の道具を足さない限り、確かめられない。
- 替えるときの手間: code と test を、全部書き直す。データの定義や設定を、言語の外の file (SQL、YAML など) に置くと、
  その分は残せる。入口を CLI か HTTP にしておくと、呼ぶ側は置き換えで済む (`DP-6`)。
