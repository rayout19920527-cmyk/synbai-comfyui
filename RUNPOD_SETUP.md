# RunPod はじめてガイド（SYNBAI ノート用）

> Colab の代わりに RunPod でノートを動かすための、初回セットアップ手順書。
> 一度やれば終わりの作業（STEP 1〜4）と、毎回やる作業（STEP 5）に分かれています。
> 難しいのは STEP 2 の rclone だけ。ここは書いてある通りに打てば OK。

---

## 全体像（何をするのか）

```
[あなたの PC]                       [RunPod]
 rclone 設定ファイルを 1 回作る  →   Pod（クラウド GPU マシン）にアップロード
 secrets.env（トークン一覧）を作る →  同上
                                     ↓
                              JupyterLab でノートを上から実行（Colab と同じ）
                                     ↓
                              生成画像は自動で Google Drive に送られる
                              （スマホの Drive アプリで今まで通り見られる）
```

- Google Drive は今まで通り使います（モデルも画像も同じ場所）
- Colab も引き続き使えます（ノートは両対応。**ただし Discord bot は同時に 1 つだけ起動**）

---

## STEP 1: RunPod のアカウントを作る（5 分・初回のみ）

1. https://runpod.io を開いて **Sign Up**（Google アカウントでログイン可）
2. 左メニューの **Billing** → **Add Funds** でクレジットを入金（前払い制。まず **$25** くらいで OK。クレジットカード可）

## STEP 2: PC で rclone の設定ファイルを作る（10 分・初回のみ）

rclone は「RunPod と Google Drive をつなぐ道具」です。**認証だけは PC のブラウザが必要**なので、ここだけ PC で作業します。

1. **PowerShell を開く**（スタートメニューで「PowerShell」と検索）
2. rclone をインストール:
   ```
   winget install Rclone.Rclone
   ```
   （終わったら PowerShell を一度閉じて開き直す）
3. 設定を開始:
   ```
   rclone config
   ```
4. 質問に次のように答える（**太字を入力して Enter**）:
   | 質問 | 入力 |
   |---|---|
   | e/n/d/... (New remote?) | **n** |
   | name | **gdrive** ←この名前は変えないこと |
   | Storage (種類の一覧が出る) | **drive** |
   | client_id | 何も入力せず **Enter** |
   | client_secret | 何も入力せず **Enter** |
   | scope | **1**（Full access） |
   | service_account_file | 何も入力せず **Enter** |
   | Edit advanced config? | **n** |
   | Use web browser to automatically authenticate? | **y** → ブラウザが開くので **いつもの Google アカウント**でログインして「許可」 |
   | Configure this as a Shared Drive? | **n** |
   | Keep this "gdrive" remote? | **y** |
   | 最後のメニュー | **q**（終了） |
5. 動作確認（Drive のフォルダ一覧が出れば成功）:
   ```
   rclone lsd gdrive:
   ```
6. 設定ファイルの場所を表示してメモ:
   ```
   rclone config file
   ```
   → だいたい `C:\Users\user\AppData\Roaming\rclone\rclone.conf` と出ます。**このファイルを後で RunPod にアップロードします**

## STEP 3: secrets.env を作る（5 分・初回のみ）

Colab の「🔑 Secrets」の代わりになるテキストファイルです。**メモ帳で新規ファイル**を作り、以下をコピペして自分の値に書き換え、`secrets.env` という名前で保存（デスクトップで OK）:

```
# ==== SYNBAI secrets（Colab の 🔑 Secrets と同じ値をコピペ） ====
DISCORD_BOT_TOKEN=ここにトークン
DISCORD_CHANNEL_IDS=ここにチャンネルID（カンマ区切り可）
DISCORD_GUILD_ID=ここにサーバーID
OPENROUTER_API_KEY=ここにキー
ANTHROPIC_API_KEY=ここにキー
XAI_API_KEY=ここにキー
NGROK_AUTHTOKEN=ここにトークン
NGROK_DOMAIN=ここに固定ドメイン（使っていれば）
CIVITAI_TOKEN=ここにトークン（使っていれば）
HF_TOKEN=ここにトークン（V2V を使う場合のみ）

# ==== rclone の場所（この行はこのまま） ====
RCLONE_CONFIG=/workspace/rclone.conf
```

- 値は Colab の左側 🔑 アイコン → Secrets 画面からコピーできます
- 使っていない項目は行ごと削除して OK

## STEP 4: RunPod で「保存用ディスク」と「Pod」を作る（10 分・初回のみ）

### 4-1. Network Volume（保存用ディスク＝再起動しても消えない場所）
1. RunPod の左メニュー **Storage** → **New Network Volume**
2. **Datacenter**: 使いたい GPU（L4 や A100）の在庫があるところを選ぶ（後で Pod を作るとき同じ Datacenter しか選べないので注意）
3. **Size**: **100 GB**（月 $7 くらい）/ 名前は `synbai` など
4. **Create**

### 4-2. Pod（GPU マシン本体）
1. 左メニュー **Pods** → **Deploy**
2. **GPU を選ぶ**: 画像生成なら **L4** か **RTX A5000**（24GB、1 時間 $0.3〜0.5 目安）。LoRA 学習・動画なら **A100**
3. テンプレートは **RunPod PyTorch** 系を選択
4. **Edit Template** を開いて:
   - **Container Disk**: **80 GB** に変更
   - **Network Volume**: さっき作った `synbai` を選択（`/workspace` にマウントされる）
5. **Deploy** → 1〜2 分で起動

### 4-3. JupyterLab を開いてファイルを置く
1. Pod の **Connect** ボタン → **Connect to HTTP Service [Port 8888]** → JupyterLab が開く
2. 左のファイル一覧（最初から `/workspace` が開いています）に、**ドラッグ&ドロップでアップロード**:
   - `rclone.conf`（STEP 2-6 の場所からコピーしてきたもの）
   - `secrets.env`（STEP 3 で作ったもの）
   - 使いたいノート（`synbai_discord_bridge_unified_setup.ipynb` と `synbai_discord_bridge_unified.ipynb` など）

**ここまでで初回セットアップは完了！** 🎉

---

## STEP 5: 毎回の使い方（Colab とほぼ同じ）

1. RunPod の **Pods** 画面で Pod を **Start**（止めてあった場合）
2. **Connect → Port 8888** で JupyterLab を開く
3. ノートを開いて **上から順にセルを実行**（Colab と同じ！Drive の認証ポップアップは出ません＝rclone が自動でやります）
4. 使い終わったら Pod を **Stop**（GPU 課金が止まる。Network Volume の中身は消えない）

### Colab との違い（良くなる点・変わる点）
| 項目 | Colab | RunPod |
|---|---|---|
| 強制切断 | 12〜24h で切れる | **切れない（bot 常駐可）** |
| ブラウザを閉じる | 止まることがある | **動き続ける** |
| 2 回目以降の起動 | bundle 展開+モデルコピーで数分〜 | **前回の状態が残っていて速い** |
| スマホで画像を見る | 即時 | **30〜60 秒遅れ**で Drive に反映 |
| 料金 | 月額サブスク | **使った時間ぶん**（Volume は月 $7 程度固定） |

### 料金の目安
- L4 級 GPU: 1 時間 $0.3〜0.5 → 1 日 3 時間使って月 $30〜45 くらい
- Network Volume 100GB: 月 $7 くらい
- **Pod を Stop し忘れると課金され続けるので注意**（Discord bot を常駐させたい日はつけっぱなしで OK、それが RunPod の強み）

---

## 困ったとき

| 症状 | 対処 |
|---|---|
| セルで「⚠️ rclone 不在」と出る | ネットワークの一時エラー。そのセルをもう一度実行 |
| 「Secret 'XXX' が見つかりません」 | `/workspace/secrets.env` の該当行を確認（`KEY=値` の形式、スペース不要）→ **cell1 から実行し直す** |
| rclone pull/push が動かない | JupyterLab で新規ターミナルを開いて `rclone lsd gdrive:` を実行。エラーが出るなら rclone.conf のアップロード先が `/workspace/rclone.conf` か確認 |
| 生成画像がスマホで見えない | 30〜60 秒待つ。それでも出ないときは push デーモンのセル（cell3）が実行済みか確認 |
| Colab に戻りたい | ノートはそのまま Colab でも動きます（何も変更不要） |

> ⚠️ **注意**: Discord bot（bridge ノート）は Colab と RunPod で**同時に起動しない**こと（設定の保存がぶつかります）。どちらか片方だけ。
