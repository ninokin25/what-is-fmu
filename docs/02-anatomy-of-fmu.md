# 第2章 FMUの中身を解剖する

## 学ぶこと

- FMU ファイルの内部構成
- modelDescription.xml の読み方
- 変数の causality（input / output / parameter など）と variability

## FMU は ZIP ファイル

`.fmu` ファイルは ZIP 形式です。拡張子を `.zip` に変えれば、普通のアーカイブとして中身を覗けます。典型的な構成は次のとおりです。

![FMU の中身](images/fmu-contents.svg)

```text
example.fmu
├── modelDescription.xml   … モデルの「仕様書」。変数一覧や対応する FMI の型が書かれる
├── binaries/
│   └── x86_64-linux/
│       └── example.so     … 計算を実行するバイナリ（プラットフォームごとにフォルダが分かれる）
├── sources/               … （任意）モデルのソースコード。含めない配布も多い
└── resources/             … （任意）テーブルデータなどの付属ファイル
```

ポイントは、**「仕様書（XML）」と「実行体（バイナリ）」が分かれている** ことです。受け取り側のツールは、まず XML を読んで「このモデルにはどんな入出力があるか」を知り、それからバイナリを呼び出して計算させます。

## modelDescription.xml の読み方

XML の中心は `<ModelVariables>` で、モデルの全変数が列挙されます。各変数は `<ScalarVariable>` 要素で、次のような属性を持ちます。

| 属性 | 意味 |
|---|---|
| `name` | 変数名（例：`h`, `v`, `motor.torque`） |
| `valueReference` | ツールがバイナリと値を受け渡すための ID |
| `causality` | その変数の役割（下表） |
| `variability` | 値が変わる頻度（continuous / discrete / constant など） |
| `initial` | 初期値の扱い（exact / approx / calculated） |

### causality の種類

| causality | 意味 | 例 |
|---|---|---|
| `parameter` | シミュレーション中は変わらない調整値 | 質量、ばね定数 |
| `input` | 外から与える入力 | アクセル開度、目標回転数 |
| `output` | モデルが外へ出す出力 | 車速、モータ電流 |
| `local` | モデル内部の変数（観測用に公開されることがある） | 内部状態量 |
| `independent` | 独立変数（通常は時間） | time |

この causality が読めるようになると、初めて見る FMU でも「何を入れれば、何が出てくるか」が XML だけで判断できるようになります。これは実務でも最初にやる確認です。

## FMI の2つの型（インターフェース種別）

FMU には、計算の進め方の違いで2種類あります。詳しくは第4章で実行しながら比較しますが、名前だけ先に紹介します。

- **Model Exchange（ME）**：FMU は微分方程式の右辺だけを提供し、積分（ソルバ）は呼び出し側が持つ
- **Co-Simulation（CS）**：FMU 自身がソルバを内蔵し、呼び出し側は一定間隔で入出力を交換するだけ

SILS のように他ソフトウェアと組み合わせる用途では、CS がよく使われます。

## 演習

1. 第3章のサンプルを先に実行して `BouncingBall.fmu` を取得する
2. FMU を ZIP として展開し、`modelDescription.xml` を開く
3. 変数 `h` と `v` の causality を確認する（どちらも output のはず）

<details>
<summary>演習の確認ポイント</summary>

BouncingBall のモデル変数は `h`（高さ）と `v`（速度）で、両方とも `causality="output"`、`variability="continuous"` です。入力を持たない、最も単純な FMU の例になっています。
</details>

## 次へ

中身の見方が分かったら、いよいよ FMU を動かします。

→ [第3章 はじめてのFMU実行](03-run-first-fmu.md)
