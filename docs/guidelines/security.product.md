# security.product

- 開くとき: 性質 `network`、`people`、`publish`。鍵、入口、依存を足すとき。鍵か data が漏れたとき。脆弱性の知らせが来たとき
- 考え方: DP-4、DP-13

守りは、入口を開ける前に決め、破られた後の手順も先に書く。守る物が少ないほど、守ることも減る。

## 守ること

1. 何を作るか、何が悪くなりうるか、どうするか、それで足りるか、の 4 つに答える。入口か、持つ data が増えたら書き直す。
   - 記録: 4 つの答えと、書いた日がある。
2. 履歴も含めて、repo に鍵が無い状態を保つ。push の前か CI で検査する。
   - 機械: 鍵の形の文字列を、最新の commit に入れても、後で消した過去の commit に入れても、検査が落ちる。
3. 鍵は product と環境ごとに分ける。用途と替え方を一覧に書き、値は書かない。値を command の引数で渡さない。(見た 4)
   - 記録: 一覧がある。public な repo では、repo の外に置く。
4. 鍵が漏れたら、repo から消す前に失効させる。替える手順は、漏れる前に 1 回通しておく。
   - 記録: 替えた日と、使う側が新しい鍵で動いたことがある。
5. 本番に触れる account は、多要素認証にし、入れなくなったときの回復の手段を持つ。
   - 記録: 見た日がある。どの account かは、public な repo に書かない。
6. 外から来た値は、入口で全部検査し、型のある値に変えてから中へ渡す。受け付ける形を書き、ほかを断る。
   - test: 欠けた項目、余分な項目、大きすぎる入力を渡すと、断る。
7. 出力は、出す先に合わせて encode する。SQL には、値を parameter で渡す。
   - test: 引用符と tag を含む値を渡すと、そのままの文字として出る。
8. 知らない人が送れる入口では、受け取る側が毎回許可を見て、回数に上限を置き、通信を暗号化する。
   - test: 通さない人の送った物は、断られるか捨てられ、data の変更も外への送信も起きない。他人の data の ID では断られる。読むだけの人の変更は断られる。上限を超えると断られる。暗号化しない通信では、data が返らず、変更も起きない。
9. 脆弱性を見る人と、直すまでの日数を決める。漏れたときに知らせる相手と期限を調べておく。公開するなら連絡先を置く。
   - 記録: 見る人、日数、知らせる相手と中身と期限、調べた日がある。
10. 依存を足す前に、今あるもので済むか、名前が正しいか、最後の release がいつか、license が使い方に合うかを見る。
    - 機械: 依存の license を、許す一覧と照らす。一覧が無ければ、見た結果を記録で残す。

## 当てない場面

鍵を持たず、外から来た値を読まず、自分だけが使う道具。

## 省く、足す

- 省く: 使う人が自分だけで、手元で動かし、性質 `network` も無いなら、1 は 4 行で済ませる。外から来る文字列と、持っている鍵の 2 つは必ず入れる。
- 省く: bot の message や mail を取りに行く入口では、8 を「公開する入口」の表の右の列で見る。(判断)
- 省く: 性質 `network` が無ければ、8 は当てはまらない。性質 `people` も無ければ、9 の知らせる相手は「無い」と書く。
- 省く: 持つ人の情報が[公開の物](../requirements/README.md#product-の性質)だけなら、9 の知らせる相手は「漏れと脆弱性」の表で 1 回調べ、無ければ「無い」と、調べた日を書く。(判断)
- 足す: 支払いか健康の情報を持つなら、専門の人に聞く問いを、公開の前に書く。当たる決まりは、答えをもらうまで決めつけない。
- 足す: 知らない人に account を作らせるなら、[OWASP ASVS 5.0.0](https://asvs.owasp.org/) の Level 1 を、公開の前に 1 回当てる。(判断)

## 脅威を 1 枚に書く

手元で自分だけが使い、性質 `network` も無い道具なら、4 つの問いに 1 行ずつ、次の 4 行で足りる。(判断)

```text
何を作るか: 記事を集めて要約し、自分に送る。鍵は 2 つ (送信と LLM)
何が悪くなりうるか: 記事の中の文字列が command や link として働く。鍵が log に出る
どうするか: 値は shell を通さず渡す。link は元の記事の URL だけ残す。log は出してよい項目だけにする
足りるか: 足りる。ほかの人に見せる画面か、指示を受ける bot を足したら書き直す (2027-01-10)
```

性質 `network` があるなら、使う人が自分だけでも、守る物、入口とそこに届く人、信頼が変わる境目を足す。境目は、browser と server の間、chat の service と product の間、一般の人と管理者の間にある。
境目ごとに、なりすまし、書き換え、「していない」という言い逃れ、漏れ、止められること、権限を超えることを見る。
見つけたものには、減らす、機能ごとやめる、ほかに任せる、受け入れる、のどれかを必ず選ぶ。1 枚に収まる量でよい。(判断)
受け入れるなら理由を書く。守りの抜けになる行は、public な repo に置かず手元に残す。(判断)
許可を確かめられないときは断る。例えば、権限を引く DB が落ちていたら、通さずに失敗を返す。
入口、持つ data の種類、権限、外の service、LLM に渡す道具のどれかが増えたら書き直す。(判断)
侵入の試験は遅らせてよい。頼むのは、他人のお金か、漏れると取り返せない data を持つときにする。(判断)

## 鍵と account

一覧は、1 つの鍵を 1 行で書く。用途、できること、環境と使う所、置き場、期限、替え方、替えた日を並べる。止めずに替えられない鍵には、そう書く。

- 鍵には、要る操作だけを許す。使い回すと、漏れたときに、どこから漏れたかも、何を止めればよいかも分からない。
- 置き場は、手元なら OS の保管庫、cloud なら秘密の置き場にする。値は標準入力か置き場から渡す。
  引数は、同じ machine のほかの利用者から、process の一覧で見えることがあるためである。(見た 4)
- 環境変数で渡すことは、薦める資料と、漏れやすいので避けよと書く資料がある。どちらかに決めず、鍵を読む code を 1 か所にする方を選んだ。
  渡し方だけを後から替えられるためである。(判断)
- 期限の短い鍵を選べるなら、そちらを使う。CI から cloud へは、保存した鍵でなく、job ごとに発行される鍵 (OIDC) で入る。
- DB の利用者は、管理、schema の変更、ふだんの処理で分ける。(見た 2)
- 私的な data を持つ file は、作るときに、所有者だけが読める権限にする。(見た 3) 鍵を持つ file も同じにする。(判断)

ふだん替えるときは、新しい鍵を足し、使う側を移し、古い鍵を失効させる。動いている process は、起動し直すまで古い鍵を持ち続ける。(見た 1)
暗号化の鍵は、古い data を読み終えるまで消さない。
守る account は、code の置き場、cloud、domain、package の registry、支払いと、それらを回復できる mail にする。(判断)
回復の code は、失う machine とは別の所に置く。(判断) 回復の手段は、login より弱くしない。

## 入力と出力

入力の検査は、受け付けてよい値かを見る。出力の encode は、値を文字のまま出す。片方はもう片方の代わりにならない。
例えば `O'Brien` は正しい名前なので、入力では断らない。SQL や HTML に文字列の連結で入れると、引用符が区切りとして働く。
外から来た値には、利用者の入力のほかに、外の service の応答、file、message、LLM の出力を入れる。(判断)
検査では、大きさと深さの上限を、読み取る前に当てる。次に型、範囲、要る項目、余分な項目を見て、1 つでも合わなければ全体を断る。
通ったら型のある値に変え、中の code はその型だけを受け取る。今の状態で許される値かは、中心の機能で見る。(判断)

| 出す先 | すること |
| --- | --- |
| SQL | 値は parameter で渡す。表と列の名前は parameter にできないので、code に書いた一覧から選ぶ |
| HTML | template の自動の encode を切らない。本文、属性、script、URL では仕方が違う。link は、許す scheme を決めて照らす。`javascript:` の URL は encode しても code として動くので、http と https だけから始める (判断) |
| 利用者が書いた HTML | encode でなく、許す tag、属性、URL の scheme のほかを全部外す library (HTML sanitizer) を通す。許した tag に `onerror` や `javascript:` の link を付けて渡し、外れることを test で見る |
| OS の command | できれば呼ばない。呼ぶなら shell を通さず、引数を 1 つずつ渡す。`-` で始まる値が option になることも防ぐ |
| file | 名前は自分で作る。種類は、送られた Content-Type を信じずに見る。公開の directory の外に置く |
| 利用者が渡した URL への通信 | 行き先を一覧で絞る。絞れなければ、名前を引いた後の address が公開のものかを見て、その address へつなぐ。転送は自動でたどらない |

## 公開する入口

最低で次の 6 つを付ける。認証と認可をどこに置くかは、`design.auth-boundary` が持つ。
右の列は、ほかの service が受けた物を product が取りに行く入口に使う。相手が product に直にはつながらないので、減る。(判断) webhook で受ける bot は、左の列で見る。

| 付けるもの | 中身 | 取りに行く入口 (bot、mail) では |
| --- | --- | --- |
| 許可 | 操作と、対象の data の両方を、request のたびに見る。button を隠すことや、推測しにくい ID を、代わりにしない | 要る。読んだ物の 1 つずつで、送り主と、操作と、対象の data を見る。許可しない物は、何もせずに捨てる (見た 1) |
| session | 期限を server で持つ。login と権限の変更で ID を作り直し、logout で server 側を無効にする。cookie には `Secure`、`HttpOnly`、`SameSite` を付ける | 要らない。login が無い |
| 別の site からの操作 | 読むだけの request で状態を変えない。変える request は、framework の CSRF の守りで断る。`SameSite` だけに頼らない | 要らない。browser から届かない |
| 回数の上限 | 利用者ごとに置く。1 回ごとに費用がかかる入口では、全体の費用にも上限を置く。login の失敗は、IP だけでなく account でも数える | 要る。通すのが自分だけで、ほかの人の物を LLM や送信の前に捨てるなら、省いてよい |
| 通信 | 全部の path を HTTPS にする。証明書の更新を自動にし、期限が近いことを知らせる。DB への接続でも証明書を検査する (見た 1) | service への接続を必ず暗号化する。暗号化できないときと、証明書の検査に失敗したときは、つながない。人と service の間は、その service が持つ |
| webhook の署名 | 本文を読み取る前の、届いたままの形で検査する。合わなければ断る。正しい知らせも 2 回届くことがあるので、出来事の ID を鍵にして 1 回分にする (`design.failure-handling`)。同じ ID の正しい知らせを 2 回渡し、更新と送信が 1 回で済むことを test で見る | 署名は要らない。同じ物を 2 回読んでも 1 回分にすることは、同じ |

bot の送り主は、service が付けた ID で見る。名前と本文は、送る人が書けるためである。(判断)
mail の差出人は偽れる。差出人が合うことだけを理由に、指示を実行しない。誰の mail でも読むなら、通してよい人は全員と決め、中身は値として扱う。(判断)

session の期限は product が決める。多要素の login なら、放置で 1 時間、全体で 24 時間を超えないところから始める。(判断)
公開の認証局が出す証明書は、2029-03-15 から最長 47 日になる。手で更新する手順は続かない。
最初は認証付きで、招いた人だけに開ける。(判断) 誰でも送れる入口は、表で要るとした物が揃ってから開ける。前段で攻撃を弾く製品 (WAF) は遅らせてよい。(判断) 入れても、上の代わりにはしない。

## 漏れと脆弱性

鍵が漏れたとき。

1. 知った時刻と、どの鍵かを書き、その鍵を失効させる。product が止まるとしても先にする。(判断)
2. 漏れた道を塞ぐ。log に出たのなら、出る所を直すか止める。塞ぐ前に新しい鍵を置くと、同じ道でまた漏れる。
3. 新しい鍵を置き、使う process を全部起動し直す。古い鍵で断られることも見る。
4. 相手の service に残る利用記録を控え、漏れた時から後に、覚えの無い操作が無いかを見る。人の data に触れていたら、下の手順へ進む。
5. repo から漏れたなら、守ることの 2 の検査が通した理由も直す。履歴を書き換えても clone と fork に残るので、失効の代わりにしない。

data が漏れたか、侵入の疑いがあるとき。

1. 知った時刻を書く。知らせる期限は、ここから数えることがある。
2. 入口を閉じるか、送信を止める。log と disk を控えるまで、machine を消さない。(判断)
3. 誰の、どの項目が、いつからいつまで見えたかを書く。分からないことは「分からない」と書く。
4. 調べておいた相手と期限に従い、届け出て、本人に知らせる。全部が分かるまで待たない。

当たる決まりは、公開の前に次の問いで調べ、答えと日付を残す。迷うもの、お金と健康の情報、子供の data は、弁護士か所管の役所に聞く。(判断)

| 問い | 公式の資料 |
| --- | --- |
| 日本の法令で、漏れたときに届け出が要るのはどの場合で、いつまでか | [個人情報保護委員会: 漏えい等の対応](https://www.ppc.go.jp/personalinfo/legal/leakAction/) |
| EU に居る人が使うか。使うなら、誰に、いつまでに知らせるか | [EDPB: Data breaches](https://www.edpb.europa.eu/sme/assess-the-risks/data-breaches_en) |
| 画面から外の解析や広告へ、利用者の情報を送るか | [総務省: 外部送信規律](https://www.soumu.go.jp/main_sosiki/joho_tsusin/d_syohi/gaibusoushin_kiritsu.html) |
| 物か service を network で売るか。宣伝の mail を送るか | 消費者庁の[特定商取引法](https://www.caa.go.jp/policies/policy/consumer_transaction/specified_commercial_transactions/)と[特定電子メール法](https://www.caa.go.jp/policies/policy/consumer_transaction/specifed_email/) |

依存の脆弱性の知らせを on にする。(判断) 届いたら、外から届くか、もう悪用されているか、乗っ取られるかで分ける。日数は、知った日から数え、次の 3 つから始める。上から見て、最初に当たったものを使う。
米国の政府機関向けの期限 (BOD 26-04) の 16 通りを、どれも元より遅くならないように 3 つへ縮めた。(判断)

- 3 日: 悪用が確認された。または、外から届く所にあり、乗っ取られるか、data の大半を読まれるか書き換えられる。
- 14 日: 外から届く所にある、ほかのもの。
- 60 日: 残りの全部。

直した版が無ければ、同じ日数のうちに、機能を止めるか入口を閉じる。(判断) 使っていない機能の脆弱性なら、直さない理由と見直す日を書く。(判断)
code を公開するなら、非公開で知らせられる連絡先を `SECURITY.md` に置き、返事をするまでの日数を書く。

## license と依存

まず、標準の機能か、もう入っている依存で済まないかを見る。数十行で書けるなら自分で書くが、暗号と認証は自分で書かない。(判断)
足すなら、公式の page から名前をたどる。似た名前の偽物があるためである。最後の release が 12 か月より前なら、保守が続いているかを調べる。
一緒に入る依存の数も見る。license の無い code は使わない。

- 手元で動かすだけなら、GPL も、直して自分で使う分には公開の義務は無い。
- network 越しに使わせるなら、AGPL は、直した版を使う人に、source を受け取る機会を渡すよう求める。
- 配るなら、MIT は著作権の表示と許諾の文を添える。Apache-2.0 は license の文を添え、元の著作権の表示を残し、`NOTICE` があればその表示も入れる。直した file には、直したと書く。GPL は source も渡せるようにする。

手元だけの product も、後で配ることがある。依存と license の一覧を command で出せるようにしておく。(判断) 写した code、画像、font、data には、license と、元の場所 (判断) を近くに書く。
自分の code を公開するなら、公開の前に `LICENSE` を置く。無ければ、ほかの人は使えない。使わせないつもりなら、README にそう書く。
一度許した license は取り消しにくいので、迷う間は「使わせない」と書く。(判断) 替えにくい依存は、保守が続いているかを年に 1 回見る。(判断)

## 出どころ

- [Threat Modeling Manifesto](https://www.threatmodelingmanifesto.org/)、[OWASP Threat Modeling](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): 4 つの問い、境目と答えの種類
- [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)、[Twelve-Factor: Config](https://12factor.net/config): 鍵の一覧、分け方、替える順。環境変数は、前者が避け、後者が薦める
- GitHub の [Removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)、[OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): 失効が先であること、job ごとの鍵。[OSPS Baseline v2026.08.28](https://baseline.openssf.org/versions/2026-08-28.html): repo に鍵を入れないこと、多要素認証、連絡先、直す基準を書くこと
- OWASP の [Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)、[XSS](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)、[SQL Injection](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)、[OS Command](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html)、[File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)、[SSRF](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): 入力の検査と、出す先の表。[RFC 5321 の 7.1](https://www.rfc-editor.org/rfc/rfc5321#section-7.1): mail の差出人を偽れること
- OWASP の [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)、[Session](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)、[CSRF](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)、[Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)、[MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)、[TLS](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)、[Webhook](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html)、[API4:2023](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/): 公開する入口の表、session の期限、証明書の日付
- [BOD 26-04](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk): 直すまでの日数。前の BOD 19-02 と 22-01 は取り消された。[個人情報保護委員会: ガイドライン (通則編)](https://www.ppc.go.jp/personalinfo/legal/guidelines_tsusoku/): 知った時から数えること、分かった分だけで先に届け出ること
- [Evaluating Open Source Software](https://best.openssf.org/Concise-Guide-for-Evaluating-Open-Source-Software)、[GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html)、[MIT](https://opensource.org/license/mit)、[Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0)、[REUSE 3.3](https://reuse.software/spec-3.3/)、[choosealicense.com](https://choosealicense.com/no-permission/): 依存を足す前に見ること、license の義務
