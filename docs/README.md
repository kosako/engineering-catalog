# 観点の目次

engineering-catalog が扱う観点を、分野ごとに並べた索引です。文書の種類 (設計の考え方、要求、指針、技術の項目、
組み合わせ) とは別の軸で、観点から今ある文書を引くために使います。

観点の文は、業界や会社、規模に依らない production の大元として書きます。product の性質に合わせた調整は、各文書の
使う場面と使わない場面、または [DP-4](principles.md#dp-4) で扱います。

分野と観点は暫定です。書籍、規格、公開された framework やガイドの分け方を見比べて決めました。「今ある文書」の
欄は、次の 4 通りに書き分けます。

- 書き分けの無い行: その観点を主題にする文書があります。
- 「一部」: その観点のうち、一部の場面だけを扱う文書があります。扱っている場面が文書の名前から分かりにくいときは、括弧に書きます。
- 「まだ無い」: この repo に、その観点の文書がまだありません。観点の文は、product で使う場面が出たときに、
  要求か指針として書きます。
- 「まだ無い。agent-tools が持つ」: この repo には無く、今は agent-tools の
  [production レール](https://github.com/kosako/agent-tools/tree/main/shared/skills/personal-production-rail) や運用の
  決まりが細目を持つ観点です。

分野 3 (実装) と分野 12 (AI agent による開発の進め方) は、置き場で分けます。product の repo に置くもの (agent 向けの
指示を書く file の形、事前の規約と事後の検査の組み合わせ) は、engineering-catalog が持ちます。agent の動かし方
(権限と隔離、作業の単位と人の判断) と、code の書き方と review の判定は、agent-tools が持ちます。

前半の 9 分野は、決める、作る、確かめる、届ける、観測する、動かす、保つ、の順に並べました。後半の 3 分野は、
工程をまたいで現れるので、前半に重ねて読みます。

## 分野

1. [要求と品質目標](#1-要求と品質目標)
2. [設計とアーキテクチャ](#2-設計とアーキテクチャ)
3. [実装](#3-実装)
4. [データと DB](#4-データと-db)
5. [QA (検証とテスト)](#5-qa-検証とテスト)
6. [delivery (版管理、CI、リリース)](#6-delivery-版管理ciリリース)
7. [観測 (Observability)](#7-観測-observability)
8. [運用と信頼性](#8-運用と信頼性)
9. [保守と進化](#9-保守と進化)
10. [セキュリティ、プライバシーと法令](#10-セキュリティプライバシーと法令)
11. [LLM を使う機能](#11-llm-を使う機能)
12. [AI agent による開発の進め方](#12-ai-agent-による開発の進め方)

## 1. 要求と品質目標

何をもって正しいとし、どの品質を重く見るかを決める分野です。

| 観点 | 今ある文書 |
| --- | --- |
| 利用者、用途、寿命と保守体制 | [設計の考え方](principles.md) の [DP-4](principles.md#dp-4) と [DP-5](principles.md#dp-5) |
| 期待する振る舞いと受け入れ条件 | 一部。指針 [testing.writing-tests](guidelines/testing.writing-tests.md) (成り立つことを性質として書く) |
| 品質特性の選択と優先順位 | 一部。[DP-4](principles.md#dp-4) (利用範囲と寿命で硬さを選ぶ) |
| product の重さに合わせた水準 | 一部。[DP-4](principles.md#dp-4) と、要求の[外すときの記録](requirements/README.md#外すときの記録の置き場) |
| 使いやすさとアクセシビリティ | まだ無い |

## 2. 設計とアーキテクチャ

構造と境界、外の失敗と取り消せない操作への備え、実行の形、判断の記録を決める分野です。

| 観点 | 今ある文書 |
| --- | --- |
| 技術の選定と採用段階 | [DP-1](principles.md#dp-1) から [DP-3](principles.md#dp-3) と、[技術の項目](technologies/README.md) |
| 構造、境界と複雑さ | 一部。[DP-6](principles.md#dp-6)、[DP-7](principles.md#dp-7)、組み合わせ python-uv の[決まりやすい構造](bundles/python-uv.md#決まりやすい構造) |
| 横断の決まり | 一部。[DP-8](principles.md#dp-8) と指針 [design.auth-boundary](guidelines/design.auth-boundary.md) (認証、認可、課金だけ) |
| 失敗を前提にした設計と取り消せない操作 | 一部。指針 testing.writing-tests の[操作の列を道具に作らせる test](guidelines/testing.writing-tests.md#操作の列を道具に作らせる-test) (test の側) |
| 外との契約と互換性 | 一部。指針 testing.real-conditions の[外の service の応答](guidelines/testing.real-conditions.md#外の-service-の応答) (相手の側) |
| 実行の形と実行時の契約 | 一部。指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) |
| 判断の記録と文書 | 一部。技術の項目の[選定の記録の形](technologies/README.md#選定の記録の形) (技術の選定だけ) |

## 3. 実装

書かれた code の読みやすさと、異常系の書き方を扱う分野です。

| 観点 | 今ある文書 |
| --- | --- |
| code の分かりやすさ | まだ無い。agent-tools が持つ (production レール) |
| 異常系と防御的な書き方 | まだ無い。agent-tools が持つ (production レール) |
| 規約と言語ごとの書き方 | 一部。要求 [quality.lint-format](requirements/quality.lint-format.md) (共通の規則を読む) |

## 4. データと DB

data の形と整合性、schema の変更、backup と restore、保持と削除を扱う分野です。

| 観点 | 今ある文書 |
| --- | --- |
| データストアの選定、データモデルと表し方 (時刻の扱いを含む) | 一部。技術の項目の[一覧](technologies/README.md#一覧) (行だけ) |
| 制約、整合性と並行性 | 一部。指針 testing.real-conditions の [DB の種類](guidelines/testing.real-conditions.md#db-の種類) (DB による違いを test で見る) |
| schema の変更と migration | 一部。指針 testing.real-conditions の [DB の種類](guidelines/testing.real-conditions.md#db-の種類) |
| backup、restore と消失への備え | まだ無い |
| 保持、削除と最小化 | まだ無い |
| 取り込みと派生データ | 一部。指針 testing.writing-tests の[操作の列を道具に作らせる test](guidelines/testing.writing-tests.md#操作の列を道具に作らせる-test) と、指針 testing.real-conditions の[外の service の応答](guidelines/testing.real-conditions.md#外の-service-の応答) |

## 5. QA (検証とテスト)

test の戦略と書き方、本物に近い条件、静的検査、review、証跡を扱う分野です。

| 観点 | 今ある文書 |
| --- | --- |
| test の戦略と配分 | 一部。指針 [testing.writing-tests](guidelines/testing.writing-tests.md) (書き方の選び方) |
| test の書き方と技法 | 指針 [testing.writing-tests](guidelines/testing.writing-tests.md) と、組み合わせ python-uv の[指針の道具](bundles/python-uv.md#指針の道具) |
| 本物に近い条件での検証 | 指針 [testing.real-conditions](guidelines/testing.real-conditions.md) |
| 静的検査 (lint、型) | 要求 [quality.lint-format](requirements/quality.lint-format.md) と [quality.type-check](requirements/quality.type-check.md) |
| code review と保証の独立性 | 一部。要求の[書き方](requirements/README.md#書き方) (各要求の「確かめ方」に、review で見る所を書く)。AI どうしの review の決まりは agent-tools が持つ |
| 検証の証跡と検査の効き目 | 一部。要求 [testing.ci-test-evidence](requirements/testing.ci-test-evidence.md) と[点検](../checks/ci-evidence/README.md) (証跡の側) |
| 品質の計測と改善 | まだ無い |

## 6. delivery (版管理、CI、リリース)

版管理、環境の再現性、CI、依存の更新、deploy と切り戻し、共有の部品を扱う分野です。

| 観点 | 今ある文書 |
| --- | --- |
| 版管理と変更の単位 | まだ無い。agent-tools が持つ (運用の決まり) |
| 環境と build の再現性 | 一部。要求 [quality.lint-format](requirements/quality.lint-format.md) (手元と CI で同じ設定と版の道具)、組み合わせ [python-uv](bundles/python-uv.md) (部品の版の固定)、指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) (起動するものを本番と同じ経路で作る) |
| CI の pipeline | 組み合わせ python-uv の[部品](bundles/python-uv.md#部品)と [template の当て方と更新](bundles/python-uv.md#template-の当て方と更新) |
| 依存の管理と更新 | 要求 [deps.update-automation](requirements/deps.update-automation.md) |
| deploy、release と切り戻し | 一部。指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) (入れ替える間の停止) |
| 共有の部品と template の展開 | README の[版](../README.md#版)と、組み合わせ python-uv の [template の当て方と更新](bundles/python-uv.md#template-の当て方と更新) |

## 7. 観測 (Observability)

何が起きているかを、外から分かるようにする分野です。

| 観点 | 今ある文書 |
| --- | --- |
| log と記録 (監査と LLM の呼び出しの記録を含む) | 一部。指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) (起動した後の log) と、指針 design.auth-boundary の[観点](guidelines/design.auth-boundary.md#観点) 4 (記録に残す名前) |
| metric と dashboard | まだ無い |
| trace と処理の流れの追跡 | まだ無い |
| alert と、動かなかったことの検知 | 一部。指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) (最後に受け取れた時刻、動き始めた後の失敗) |
| health check と自己点検 | 一部。指針 testing.real-conditions の[動き続けるものを起動するとき](guidelines/testing.real-conditions.md#動き続けるものを起動するとき) (動いていることと、使う先まで届くことを分けて見る。起動した後の確かめ方だけ) |

## 8. 運用と信頼性

稼働中に何が壊れ、どう戻すかを扱う分野です。

| 観点 | 今ある文書 |
| --- | --- |
| 起動、常駐と定期実行 | 一部。指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) (起動するときの確かめ方) |
| 信頼性の目標 | まだ無い |
| 障害対応と振り返り | まだ無い |
| 性能、容量と費用 | 一部。[DP-4](principles.md#dp-4) と、指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) (検証用の環境の費用と片付け) |
| 運用の自動化と runbook | 一部。指針 testing.real-conditions の[起動して分かったことの残し方](guidelines/testing.real-conditions.md#起動して分かったことの残し方) (起動の確認を手順に組み込み、見た範囲を手順書に書く。起動のときだけ) |
| 本番投入前の点検 | 一部。指針 testing.real-conditions の[起動の環境](guidelines/testing.real-conditions.md#起動の環境) (本番と同じ条件で 1 回起動する) |

## 9. 保守と進化

既存の code を壊さずに変え、構造の崩れを止め、作り直しと廃止に備える分野です。

| 観点 | 今ある文書 |
| --- | --- |
| refactoring と既存 code の安全な変更 | 一部。指針 testing.writing-tests の[出力を丸ごと保存して比べる test](guidelines/testing.writing-tests.md#出力を丸ごと保存して比べる-test) (今の振る舞いを固める) |
| 構造の崩れを自動で止める | 一部。指針 design.auth-boundary の[観点](guidelines/design.auth-boundary.md#観点) 3 と 5 (入口ごとの認可の確認漏れと、決めた所以外での判定の呼び出しを test で見る) |
| 技術的負債とリスクの記録 | 一部。要求の[外すときの記録](requirements/README.md#外すときの記録の置き場) (基準の例外だけ) |
| 見直しと作り直し | [DP-5](principles.md#dp-5)、[DP-6](principles.md#dp-6)、技術の項目の[選定の記録の形](technologies/README.md#選定の記録の形) (見直すきっかけ) |
| 非推奨と廃止 | 一部。技術の項目の[推奨度](technologies/README.md#推奨度) (新規非推奨) と、要求の[条件を変えるとき](requirements/README.md#条件を変えるとき) |

## 10. セキュリティ、プライバシーと法令

product を守ることと、開発の process を守ることを扱う分野です。設計、実装、供給網、運用に分かれて現れます。

| 観点 | 今ある文書 |
| --- | --- |
| 脅威モデリング、信頼境界と安全な既定値 | 一部。指針 [design.auth-boundary](guidelines/design.auth-boundary.md) (認証と認可の境界だけ) |
| 認証、認可と session | 一部。[DP-8](principles.md#dp-8) と指針 [design.auth-boundary](guidelines/design.auth-boundary.md) |
| 入力の検証と出力の encode | 一部。指針 testing.writing-tests の[入力を道具に作らせる test](guidelines/testing.writing-tests.md#入力を道具に作らせる-test) (外から来た文字列を調べる関数の test の例)。実装の細目は agent-tools が持つ (production レール) |
| secret の管理 | 一部。要求 [ci.hardened-workflow](requirements/ci.hardened-workflow.md) と、指針 testing.real-conditions の[外の service の応答](guidelines/testing.real-conditions.md#外の-service-の応答) (鍵を CI に置かない) |
| 供給網と CI の守り | 一部。要求 [ci.hardened-workflow](requirements/ci.hardened-workflow.md) と [deps.update-automation](requirements/deps.update-automation.md) |
| 脆弱性の発見と対応 | 一部。要求 [deps.update-automation](requirements/deps.update-automation.md) |
| データ保護とプライバシー | 一部。指針 testing.real-conditions の[外の service の応答](guidelines/testing.real-conditions.md#外の-service-の応答) (残す応答から鍵と人の情報を除く) |
| ライセンスと法令 | まだ無い |

## 11. LLM を使う機能

product の機能として LLM を呼ぶときの、出力の品質、信頼しない入力と出力、権限、費用を扱う分野です。開発に AI を
使うことは、分野 12 で扱います。

| 観点 | 今ある文書 |
| --- | --- |
| 出力の品質と評価 | まだ無い |
| model と prompt の変更の管理 | まだ無い |
| 入力と出力を信頼しない扱い | まだ無い |
| 渡す道具、権限と data の範囲 | まだ無い |
| 利用量と費用の上限 | まだ無い |
| 透明性と説明責任 | まだ無い |

## 12. AI agent による開発の進め方

code の大半を AI agent が書くときの、渡す文書、検査、権限、作業の単位を扱う分野です。

| 観点 | 今ある文書 |
| --- | --- |
| agent が読む文書と context | まだ無い (repo に置く agent 向けの指示の file の形)。git で追跡しない手元の参照先の note の雛形は、agent-tools が持つ |
| 事前の規約と事後の検査の組み合わせ | 一部。README の[持つもの](../README.md#持つもの) (考え方、要求、指針、部品、点検の分け方) |
| agent の権限と隔離 | まだ無い。agent-tools が持つ |
| 作業の単位と人の判断 | まだ無い。agent-tools が持つ (運用の決まり) |
| process の規模に合わせた縮め方 | 一部。技術の項目の[選定の記録の重さ](technologies/README.md#選定の記録の重さ) |
