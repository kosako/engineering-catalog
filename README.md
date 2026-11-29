# engineering-catalog

技術の選定、品質の基準、共有の CI の部品と template を、複数の個人 product で再利用するための repo です。

## 状態

準備中です。今あるのは repo の土台 (license、agent 向けの決まり、Dependabot、この repo 自身の CI) だけです。
中身は、小さい検証 (PoC) で形を確かめながら足していきます。

## 持つ予定のもの

- 技術の推奨度と、その技術を選んだときに決まりやすい構造
- 品質の要求と、その確かめ方
- 複数の product で使う CI の部品、template、共有の設定

## 持たないもの

- product ごとの仕様、計画、評価の結果。product の repo か、この repo の外に置きます。
- 検査を動かす仕組みそのもの。既存の道具を使い、この repo は期待値の意味と部品だけを持ちます。

## 名前

docs では engineering-catalog か Engineering Catalog と書き、「catalog」とだけ略しません。ほかの道具の
「catalog」(asset の登録の一覧など) と混同しないためです。

## 確かめ方

この repo の CI (`self-check`) と同じ検査を、手元では次のように走らせます。

```sh
python3 -I -B -m unittest discover -s scripts/tests -v
python3 -I -B scripts/self_check.py
```

## License

[MIT](LICENSE)
