# 技術

どの技術が、どの役割を担い、合わないときに次は何かを書く。選ぶときの考え方は [設計の考え方](../principles.md) の `DP-1` から `DP-3`、
役割の意味は [design.boundaries](../guidelines/design.boundaries.md#役割の表) にある。点検や合否は無い。

## 表

「見た数」は、code か設定で使っているのを見た product の数を指す。

| ID | 役割 | 推奨度 | 見た数 | 使う場面 | 避ける場面と次の候補 | 替えるときに動くもの |
| --- | --- | --- | --- | --- | --- | --- |
| `python` | なし | 選択可 | 2 | data の加工、batch、CLI、外の API を呼ぶ処理 | 画面が中心なら `typescript`。長く使い続け、しっかり作り込む product。(判断) 1 つの file で配る道具と、重い計算が中心の product は、次の候補を決めていない | code と test の全部。SQL や YAML に置いた定義は残る。入口を CLI か HTTP にしておくと、呼ぶ側は残る (`DP-6`) |
| `pytest` | なし | 第一候補 | 2 | Python の test。小さい関数から、file や DB を使う test まで | test の道具を足したくない小さい script なら、標準 library の unittest | fixture、parametrize、差し替えを使う test の全部 |
| `typescript` | なし | 選択可 | 6 | 画面が中心の product。画面と server を 1 つの言語で書くとき | data の加工や統計の library に頼るなら `python` | code と test の全部。残るものは `python` と同じ |
| `node-test` | なし | 第一候補 | 6 | Node で動く code の test。`.tsx` も bundler も使わないとき。足す依存が無い | `.tsx` か、bundler の import の解決に頼るなら `vitest`。Node は `.tsx` を動かせない | test の code の、差し替えと前準備の書き方 |
| `vitest` | なし | 選択可 | 2 | 画面の部品など、`.tsx` か bundler を使う code の test | Node だけで動くなら `node-test` | `node-test` と同じ。加えて、bundler の設定 |
| `sqlite` | 記録の置き場 | 選択可 | 4 | 書く machine が 1 台のとき。server を立てずに始められる | 2 台以上の machine から直に書く、同時の書き込みが多い。次は client/server の DB で、製品は決めていない | data の移し替え、migration、方言に頼った SQL |
| `telegram-bot-api` | 知らせる先 | まだ決めない | 1 | | | 宛先の登録、返事の受け方 |
| `launchd-batch` | 起こす仕組み | 選択可 | 3 | 手元の mac で足りる定期の仕事と常駐 | 電源を切る machine、止まると困る仕事。次は server の定期実行で、製品は決めていない | 起動の設定、鍵の渡し方、動かなかったときの知らせ |
| `obsidian` | なし | まだ決めない | 1 | | | 書き出す file の形 |
| `pydantic` | なし | まだ決めない | 1 | | | data の型の定義と、検査の呼び出し |
| `github-actions` | なし | 第一候補 | 8 | GitHub に置いた repo の CI | GitHub の外に repo を置くとき。次の候補は決めていない | workflow の全部と、必須の check の設定 |
| `copier` | なし | 第一候補 | 2 | 複数の repo に同じ file を配り、後の版も届けるとき | 1 回置くだけなら、file を写せば足りる | 質問と、版を差し込む所。product は記録の file を消すだけで離れられる |
| `dependabot` | なし | 第一候補 | 6 | GitHub に置いた repo の依存の更新 | Dependabot が読めない lock を使うとき。次の候補は決めていない | 更新の設定 1 file と、更新の PR を見分ける仕組み |

- 「まだ決めない」の行は、2 つ目の product が選定の記録に書いたときに決める。それまでは、使ってよいが、選ぶ理由を記録に残す。
- 役割「今の人」「判断する相手 (LLM)」「動かす場所」には、まだ行が無い。product が決め、選定の記録に残す。
- `launchd-batch` では、時刻で起こす仕事は、眠っていた間の分が起きた後に 1 回走る。電源が切れていた間の分は走らない。日付をまたぐ仕事は、予定の日付と動いた日付を分ける。
- `launchd-batch` に渡る PATH は最小なので、道具の場所を設定に書く。(見た 2)
- 替えても置き換えで済むので行にしない技術: uv、ruff、mypy、typer、httpx、Hypothesis。

## 項目にする線

替えると作り直しになる技術だけを、行にする。作り直しとは、次のどれかが要ることを指す。

1. data の移し替え。
2. 動かし方の変更 (どこで、何をきっかけに動くか)。
3. code の組み立ての変更が、広い範囲に及ぶこと。例えば、ほとんどの test で前準備の渡し方が変わる。

呼び出しや設定を書き換えるだけで済むなら、多くの file に及んでも行にしない。迷うときは行にする。

- ID は技術の名前を小文字で書き、語の間を `-` でつなぐ。種類や言語を前に付けない。
- 勧めなくなっても行を残し、推奨度を「避ける」にする。
- product の名前と、product ごとの構造は書かない。

## 推奨度

| 値 | 意味 | 選ぶときに残すもの |
| --- | --- | --- |
| 第一候補 | 場面が合うなら、まずこれを選ぶ | 選んだ理由を短く |
| 選択可 | 場面が合えば選んでよい。役割にこの行しか無ければ、これから始める | 選んだ理由を短く |
| 避ける | 使っている product はそのままでよい。新しく選ばない | 比べた案と、それでも選ぶ理由 |
| まだ決めない | 勧めるだけの根拠がまだ無い | 比べた案と、選んだ理由 |

表に無い技術は、「まだ決めない」と同じに扱う。

## 選定の記録の形

product は、替えると作り直しになり、組み合わせが決めていない技術だけを、自分の repo の `.github/engineering-catalog.yaml` に書く。
当てはまる技術が無ければ、書かない。

```yaml
schema_version: 1
selection:
  fit: (何をする product で、どう動かすか。1〜3 行)
  technologies:
    - id: sqlite
      why: (選んだ理由。1〜3 行)
      alternatives: (比べた案と、選ばなかった理由。1〜3 行)
      review_when: (見直すきっかけ。日付か、後から読んでも 1 つに決まる出来事)
      detail: (詳しい記録の path。同じ repo の中。無ければ行ごと消す)
exceptions: []
```

- `id` は上の表の ID。表に無ければ、「項目にする線」の決まりで付ける。
- `alternatives` は空にしない。比べていないか、記録が残っていなければ、そう書く。後から比べたら、その日付を添える。
- `exceptions: []` は、例外が無くても書く。無い file を、読む道具が誤りとして扱うため。例外の形は [要求の README](../requirements/README.md#記録の-file-の形) にある。
- 使う部品と版は書かない。`ci.yml` と lock が正本になる。
- public な repo では、守りの抜けに当たることを書かない ([外すときの記録の置き場](../requirements/README.md#外すときの記録の置き場))。

まだ選んでいないものは、ここに書かない。書く所は [design.boundaries](../guidelines/design.boundaries.md#決めたことと決めていないこと) にある。

## 選んだ結果を表に戻すとき

product の記録に、表に無い技術が出たら、行を足す。書くのは、ID、役割、推奨度「まだ決めない」、見た数 1、替えるときに動くものだけにする。
2 つ目の product が同じ技術を記録に書いたら、残りの列を埋めて推奨度を決める。1 つの product の都合を、勧めにしないためである。

product の側の記録は、表が変わっても直さない。

## 出どころ

- [Appropriate Uses For SQLite](https://www.sqlite.org/whentouse.html): `sqlite` の使う場面と避ける場面
- [Node.js: Modules: TypeScript](https://nodejs.org/api/typescript.html): `node-test` の、`.tsx` を動かせないこと
- [Apple: Scheduling Timed Jobs](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html): `launchd-batch` の、眠っている間と電源が切れている間の動き
- [Copier: Updating a project](https://copier.readthedocs.io/en/stable/updating/): `copier` の使う場面
