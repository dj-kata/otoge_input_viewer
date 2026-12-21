# Otoge Input Viewer
IIDXコントローラ(PHOENIX WANなど)の入力可視化、リリース速度や入力密度の表示が行えるソフトウェアです。
OBSへの設定をとても楽に行うことができます。  
らぐ様の[打鍵ディスプレイツール](https://rag-oji.com/dakendisplay/)の影響を多大に受けていますが、
IIDX以外のコントローラへの対応も考えており、立ち位置としては別物であるつもりです。

作者がPHOENIX WAN/FAUCE TWOしか持っていないため他のコントローラでの検証はできていません。

A tool for displaying inputs of IIDX-controller(eg. PHOENIX WAN, ...). It is easy to configure into OBS.
This tool is inspired from [dakendisplay tool](https://rag-oji.com/dakendisplay/).

<img src="https://github.com/user-attachments/assets/bdb98658-ca48-44f1-b605-40840372ef0b" width=500px>

![image](https://github.com/user-attachments/assets/9c08a416-04e1-4937-b36a-21a1a47fde8e)

# Usage (ツールの利用方法)
1. [Releaseページ](https://github.com/dj-kata/otoge_input_viewer/releases)の一番上にあるotoge_input_viewer.zipをダウンロードして解凍する。
2. otoge_input_viewer.exeを実行する。
3. 検出するコントローラを変更したい場合は```changeボタン```を押す
4. OBSにキー入力状況を表示したい場合は、メニューバーの「OBS用テンプレート」を開き、使いたいビューの「ここをOBSへD&D」をOBSのプレビュー画面へドラッグ&ドロップする。
5. SDVXで使いたい場合やリリース計算に使うノーツ数を変更したい場合は設定画面(```メニューバー内config```)から設定を変更してください。

メイン画面において、使いたいコントローラの名前が表示されていてかつ、modeが正しければOKです。  
![image](https://github.com/user-attachments/assets/b69a9cbb-6d0a-4654-9c7b-b9f4424352d4)

## コントローラーに合わせてモードを自動で切り替える

1. コントローラーを接続し、`file → コントローラー登録…` を開きます。
2. 機器ごとに `SDVX`、`IIDX SP`、`IIDX DP` のいずれかを選んで保存します。
3. 次回から、起動時や接続時に登録したモードへ切り替わり、メイン画面に「自動」と表示されます。

異なるモードの登録済み機器を同時に使う場合は、起動時は最初に検出した機器、起動後は新しく接続した登録済み機器が優先されます。`change` でも選び直せます。登録済み機器がなければ `config` の手動モードを使います。登録を消すには「未登録」に戻してください。登録を残したまま手動で使うには、`config` で自動切替をオフにします。

自動でIIDX DPを選ぶときは、DP登録済みの機器を優先し、不足する側だけ未登録機器で補います。一時的に別のモードへ自動切替しても、DPに戻るときは接続が続いている機器の左右を引き継ぎます。同型機のDPで片側だけに登録したキー設定は、もう片方を抜き差ししても反対側には適用されません。

左右情報のない旧キー設定は、2台が接続されて入力元を特定できた場合、その側を起動中は維持します。旧設定を1台だけ接続した状態から使い始め、入力元を区別できない場合は、2台を接続し、DP表示で対象キーを再登録してください。

登録は機器の名前とSDLの機種ID（GUID）に基づきます。同じ名前・GUIDで認識される同型機はモード設定を共有します。アプリの入力モードのみが切り替わり、OBSのブラウザソースは自動では切り替わりません。

各ブラウザソースはデフォルトでは以下のように警告の文字が表示されていますが、
正しく接続されてなんらかの表示命令を受信した時点でこの文字が消えるようになっています。
(ツールの起動忘れを対策するために敢えて目立たせています)  
<img src="https://github.com/user-attachments/assets/27b4b07c-6d40-4563-98ec-afd8907c171e" width=500px>  

設定画面では、
- コントローラの種別(IIDX, SDVX)
- それ以上長い入力をロングノーツとみなすためのしきい値
- リリース速度計算のために直近何ノーツを用いるか
- 譜面密度計算のために直近何秒のノーツを見るか
- websocketで使うポート番号
- アプリ終了時に打鍵数のツイート画面を開くかどうか
- 終了時に打鍵数のログを保存するかどうか

を設定することができます。  
<img width="353" alt="image" src="https://github.com/user-attachments/assets/669497d3-4b1a-4bf4-a9e7-995decbdb4dc" />

同梱のHTMLファイルについては以下の通りとなっています。
|ファイル名|推奨サイズ|内容|
|-|-|-|
|html/iidx_falling_notes.html|480×720|IIDXのスクラッチ・鍵盤入力を上から下へ流して表示（カタログでプレイサイド・緑数字・表示期間を設定）|
|html/iidx_1p.html|700×400|IIDX 1P側|
|html/iidx_2p.html|700×400|IIDX 2P側|
|html/iidx_dp.html|1400×400|IIDX DP|
|html/sdvx.html|870×430|SDVX|
|html/iidx_1p_color.html|580×370|IIDX 1P側、リリースタイム色分け表示|
|html/iidx_2p_color.html|580×370|IIDX 2P側、リリースタイム色分け表示|
|html/iidx_dp_color.html|1200×370|IIDX DP、リリースタイム色分け表示|
|html/sdvx_color.html|870×430|SDVX、リリースタイム色分け表示|
|html/stats_only.html|800×100|統計情報のみ(1行)|
|html/stats_graph.html|800×100|統計情報のみ（リリース・密度グラフ付き）|
|html/stats_detail.html|400×180（項目名なし: 340×180）|統計情報のみ（詳細、key・scr/vol内訳付き）|
|html/scratch_speed.html|610×300|スクラッチの入力間隔をグラフ表示|

メニューバーの「OBS用テンプレート」では、各HTMLのサムネイルと推奨サイズを一覧で確認できます。
「ここをOBSへD&D」と書かれた部分をOBSのプレビュー画面へドラッグすると、ブラウザソースとして追加されます。
この方法で追加したブラウザソースには、一覧に表示された推奨サイズが自動的に設定されます。
OBSでURL追加の確認画面が表示された場合は「はい」を選択してください。
HTML配信にはWebSocketポートの次の空きポートを使用し、現在の番号はメイン画面に表示されます。
OBSだけを管理者権限で実行している場合はドラッグ&ドロップできないことがあるため、その場合は本ツールとOBSを同じ権限で起動してください。
複数のOtoge Input Viewerを同時に起動するとWebSocketポートが競合するため、必ず1つだけ起動してください。

WebSocketのポート番号はデフォルトの8765で問題ないつもりですが、
もし上手く動かない場合(他のアプリが掴んでいる等)は、他のポートに変更してみてください。
変更後は、カタログから追加したOBSブラウザソースを削除し、新しいポートで再度D&Dしてください。

メニューバーの`key config`からキーコンフィグを手動で行うこともできます。  
PHOENIX WANやFAUCE TWOではこの設定は不要ですが、  
1鍵を押しているのに2鍵が光る、みたいなデバイスをお使いの方は手動登録をお試しください。
<img width="631" alt="image" src="https://github.com/user-attachments/assets/3b639484-8862-449e-a990-55ceabcbf173" />


また、本アプリの新バージョンがリリースされた際には、
アプリ起動時にアップデート機能が動くようになっています。

## 叩いたノーツ数をX(Twitter)に投稿する
本ツールの起動時間やノーツ数をX(Twitter)に投稿する機能を追加しました。
メニューバー内の```Tweet```をクリックすると、ブラウザが開き以下のように投稿画面を開きます。

ノーツ数・起動時間については、メニューバー内の```reset counter```からリセットすることもできます。

![image](https://github.com/user-attachments/assets/ffc5d27d-a51b-431f-9d05-bed61f0bc08a)

## 2PC動作への対応
2PCでの動作に対応しました。以下の構成を想定しています。
- PC1(ゲームPC): ゲーム及びOtoge Input Viewerを起動
- PC2(配信PC): OBSでOtoge Input Viewerの情報を表示

PC1上でコマンドプロンプトからipconfigコマンドを実行してローカルIPアドレスを確認しておき、
PC2上のOBSに本ツール用のHTMLをドラッグ&ドロップし、以下のcssを設定することで2PCでも使うことができます。  
(例: PC1のローカルIPアドレスが```192.168.0.5```だった場合のPC2の設定)
```css
:root{
    --host:"192.168.0.5";
}
```
IPアドレスをダブルクオートで囲む必要がある点に注意してください。

## HTMLのカスタマイズ
詳しくは[カスタムCSSで設定できること](https://github.com/dj-kata/otoge_input_viewer/wiki/%E3%82%AB%E3%82%B9%E3%82%BF%E3%83%A0CSS%E3%81%A7%E8%A8%AD%E5%AE%9A%E3%81%A7%E3%81%8D%E3%82%8B%E3%81%93%E3%81%A8)を参照。
主な設定についてのみ記載します。

### 背景画像を設定する
以下のように背景画像を設定することができます。  
<img src="https://github.com/user-attachments/assets/90ca18f6-c383-4c9c-98ec-b0709ff94226" width=500px>  

以下の手順で設定できます。
1. ```html```フォルダ内に背景画像を置く。(ここでは、ファイル名を```bg.png```とします。)
2. ディスプレイ表示用のブラウザソースをダブルクリックし、カスタムCSSに以下を追加してOKをクリック。

```css
.background{
    background-image: url("./bg.png");
}
```
ちなみに、背景画像を少し暗くしたい場合は以下にするとできます。
rgba(0,0,0,0.65)の4つ目が不透明度で、この値が大きいほど暗くなります。適宜調整してください。
```css
.background{
    background-image: linear-gradient(rgba(0,0,0,0.65),rgba(0,0,0,0.65)),url(bg.png);
}
```
![image](https://github.com/user-attachments/assets/96d26157-6f8f-4046-9c75-170737ac9876)

## PHOENIX WANの皿をLR2モードで使う
PHOENIX WANのLR2モード(E1+E2+5鍵で切り替え)にも対応しています。
以下のカスタムCSSを設定してください。
```css
:root{
    /* 1なら左皿(1P側)をLR2モードにする */
    --scratch-left-lr2-mode: 1;
    /* 1なら右皿(2P側)をLR2モードにする */
    --scratch-right-lr2-mode: 1;
}
```

# 対応状況など
PHOENIXWAN 2022+でのみ動作確認しています。

DAO FP2007だと動かないことが分かっています。(一部キーに対するイベントが特殊なため、対応できない可能性が高いです)  
他にも上手く拾えないコントローラがあったら[作者のTwitter](https://x.com/cold_planet_)に教えていただけると助かります。(ログの送付をお願いするかもしれません)

WebSocketサーバを立ててそこでブラウザソースと通信する仕組みで動くため、
ウイルス対策ソフトのファイアウォールによって通信できない場合があるかもしれません。その際はお手数ですが通信の許可をするようにしてください。
(作者はWindows Defenderしか使っていないため、市販のウイルス対策ソフトに関する質問には答えられません。)

複数のコントローラを同時に扱う都合でDPモードが色々と複雑になっており、
コントローラの抜き差しを何度も行うと1P側/2P側の表示が合わなくなることがあります。
気になる場合は、一度アプリを終了し、コントローラ全ての接続を解除してから、再度アプリを起動して接続し直すと綺麗にデバイス番号が振られて正しく動くと思われます。  
DPモードについては作者がIIDXコンを2つ持っていないため、バグ発見時の対応にはお時間を頂く可能性が高いです。

# 今後の予定
以下機能を追加するかもしれません。

- GuitarFreaks(コナステ版公式コントローラ)への対応

# その他
不具合報告などについては、
本レポジトリのIssuesまたは[作者のTwitter](https://x.com/cold_planet_)へお願いします。

配信へのクレジット表記などは別に必須ではないですが、書いてもらえると喜びます。
```
Otoge Input Viewer
https://github.com/dj-kata/otoge_input_viewer
```
