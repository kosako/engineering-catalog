# engineering-catalog

技術の選定、品質の基準、共有の CI の部品と template を、複数の個人 product で再利用するための repo です。

水準は、個人で使う規模に抑えず、特定の業界や会社にも依らない、production の software を作るうえでの一般的な大元に
置きます。product は、この大元から性質に合わせて調整します。個人で使う product では要らない作り込みを省き、特定の
業界の product では足します。調整の考え方は、[設計の考え方](docs/principles.md) の [DP-4](docs/principles.md#dp-4)
にあります。

## 状態

準備中です。小さい検証 (PoC) で形を確かめながら、中身を足しています。今は、Python + uv の組み合わせを作っている
ところです。

## 持つもの

- [観点の目次](docs/README.md): 扱う観点を分野ごとに並べ、観点から今ある文書を引く索引。まだ書いていない観点も名前だけ置く。
- [設計の考え方](docs/principles.md): 技術や構成を選ぶときの考え方。なぜそう選ぶかを短い文で持つ。点検や合否は無い。
- [技術の項目](docs/technologies/): 技術ごとに、推奨度、使う場面、選ぶ理由、避ける場面、なりやすい構造、替えるときの手間を書く。
  今は、Python と pytest の 2 つの項目がある。
- [要求](docs/requirements/): product に求める基準。stack (言語や道具) に依らない言葉で書く。
- [指針](docs/guidelines/): 場面ごとの書き方の案内。使う場面、使わない場面、例を書く。点検や合否は無い。
  今は、test の書き方、本物に近い形での確かめ方、認証と認可の境界の 3 つがある。
- [組み合わせ (bundle)](docs/bundles/): stack ごとに、要求をどの部品で満たすか。
- 部品: 複数の product の CI で使う composite action (`actions/`)。
- template: product の repo に置く file の Copier の template (`templates/`)。入口は root の `copier.yml`。
- 点検: product の CI の証跡と記録を読み、要求の条件ごとの判定を出す script (`checks/ci-evidence/`)。手元で動かし、
  結果は残さない。

## 持たないもの

- product ごとの仕様、計画、点検の結果。product の repo か、この repo の外に置きます。
- 検査を定期的に動かす仕組み (hook や schedule)。既存の道具を使い、この repo は期待値の意味、部品、点検の script だけを
  持ちます。

## 版

repo 全体で 1 つの版を、git の tag (`v0.1.0` など) で付けます。部品も template も、同じ tag の版で使います。tag ごとに
GitHub の release を作り、何が変わったか、product の側で要る対応、取り込むと CI が落ちうるかを書きます。

- PoC の間は `0.x` にします。この間は、取り込むと CI が落ちうる変更も minor で上げ、release の説明に要る対応を書きます。
- PoC を続けると決めたら `1.0.0` にし、次のように上げます。
  - patch: product の CI の結果が変わらない直し。
  - minor: 入力や部品を足す。既定の挙動は変えない。
  - major: 取り込むと product の CI が落ちうる変更。
- 要求の条件を変えたときは、版を上げます。条件と部品が変わらない文章の直し (誤字や説明の足し) では、tag を切りません。

## 名前

docs では engineering-catalog か Engineering Catalog と書き、「catalog」とだけ略しません。ほかの道具の
「catalog」(asset の登録の一覧など) と混同しないためです。

## 確かめ方

この repo の CI (`self-check`) と同じ検査を、手元で走らせる command は [AGENTS.md](AGENTS.md#確かめ方) にあります。

## License

[MIT](LICENSE)
