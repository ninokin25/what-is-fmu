# 付録：1つのECUソフトを複数プラットフォームで評価する設計

第8章で作った SILS は「プラント FMU ＋ 制御ソフト ＋ テストハーネス」という1つの構成でした。実務では同じ制御ソフトを、評価の目的やスコープに応じて複数のテストプラットフォーム（Vector SIL Kit、dSPACE VEOS、Simulink など）で動かしたくなります。この付録では、そのための設計を整理します。

> **この付録の位置づけ**
> メインチャットでの調査（Vector SIL Kit の FMU Importer、dSPACE VEOS の FMI サポート）を受けた実務向けの設計メモです。第1〜8章のような「手を動かして確認済み」の内容ではなく、設計の考え方と、自動生成のために何を準備すべきかのチェックリストが中心です。具体的な信号名や周期は、あなたの ECU に合わせて置き換えて読んでください。

## 結論：方向性は正しい

「1つのコードベースを、目的に応じて別々のテストプラットフォームで評価する」は、車載開発では普通の考え方です。ただし、成立させるには1つだけ守るべき原則があります。

**制御ソフト本体はプラットフォーム非依存に保ち、プラットフォームとの接続部分（glue layer / アダプタ）だけをプラットフォームごとに自動生成する。**

そして、ここが前章までの話とつながる重要な点です。

- **SIL Kit で使うためだけに、すでに SIL Kit ネイティブで動いている制御ソフトを FMU 化し直すのは、原則として冗長です。** Vector 公式の FMU 統合は「FMU として既に存在するモデルを SIL Kit Participant として取り込む」ための `SIL Kit FMU Importer` で、ネイティブ接続をこれ経由に変えると、信号が汎用 Pub/Sub に潰れ（CAN フレーム等のバス表現は FMI-LS-BUS 実装 FMU でないと得られない）、Co-Simulation 専用・入力は last-is-best といった制約が増えるだけです。
- **制御ソフトの FMU 化が意味を持つのは「外に出すとき」です。** VEOS のような別基盤への持ち出し、複数ツールでの再利用、OEM↔サプライヤ間のブラックボックス納品。dSPACE VEOS は FMU の Co-Simulation インポートを公式サポートし、SystemDesk が V-ECU を FMU として書き出すのが公式ワークフローです。
- したがって正しい使い分けはこうなります。**SIL Kit 向けはネイティブ Participant のアダプタを生成し、VEOS 向けは FMU（V-ECU）のアダプタを生成する。** アプリ本体はどちらも同じ1つ。FMI は「出力形式の一つ」であって、社内の標準インターフェースではありません。

## 全体像

![複数プラットフォーム対応のアーキテクチャ](images/multi-platform.svg)

```
  テスト / シナリオ / プラント FMU
              ↕
  プラットフォーム実行基盤（作らない）
    SIL Kit 仮想時刻 / VEOS / Simulink / 実ECU
              ↕
  Glue Layer（自動生成・ここだけプラットフォーム依存）
    信号変換 / 型・単位変換 / 周期呼び出し / 初期化・終了
    バス変換（信号 ⇔ CAN フレーム / PDU）
              ↕
  Port Interface（単一の正本）
    入出力信号・パラメータ・タスク周期の定義
              ↕
  Application（プラットフォーム非依存）
    制御ロジックのみ。FMI も SIL Kit API も知らない
```

層の責務は1つずつしか持ちません。アプリは制御だけ、glue layer は接続だけ、実行基盤は時間と通信だけ、という分離が、この設計のすべてです。

## 1. インターフェース管理：Port Interface を正本にする

### 正本は1つ、機械可読に

アプリと外の世界の境界は、**Port Interface** という1つの定義ファイルに集約します。AUTOSAR 環境なら ARXML、それ以外なら YAML / JSON の信号辞書で十分です。信号ごとに最低限これを持ちます。

```yaml
# interface.yaml（例：モータ制御の一部を抜粋）
version: "1.0.0"
signals:
  - name: TargetSpeed
    direction: in
    type: float32
    unit: rad/s
    range: [0, 100]
    initial: 0.0
    task: Task_10ms
  - name: MotorSpeed
    direction: in
    type: float32
    unit: rad/s
    range: [0, 100]
    initial: 0.0
    task: Task_10ms
  - name: MotorVoltage
    direction: out
    type: float32
    unit: V
    range: [-12, 12]
    initial: 0.0
    task: Task_10ms
parameters:
  - name: Kp
    type: float32
    default: 1.0
```

ここから `modelDescription.xml`（FMU 用）も、SIL Kit の Topic 定義も、テストハーネスの信号一覧も生成します。**手書きの重複定義を作らないこと。** 定義が2か所にあれば、必ずどちらかが古くなります。

### 論理信号とバス表現を分ける

アプリが見えるのは論理信号だけです。バス表現は別ファイルに逃がします。

| 層 | 例 | 管理するもの |
|---|---|---|
| 論理信号 | `VehicleSpeed [km/h]` | 名前・型・単位・レンジ・周期 |
| バス表現 | CAN ID `0x123`、PDU `VehicleSpeed_PDU`、bit 配置 | DBC / ARXML の通信定義 |

バス忠実度が必要なテスト（診断、ネットワークマネジメント、Restbus Simulation）と、信号レベルで足りるテストはスコープが違います。ここを分けておかないと、VEOS 向け FMU でバス情報が落ちたときに詰みます。必要なら Port を「信号用」と「バス用」の2層にします。

### アプリ側の約束は周期関数だけにする

アプリが公開するのは、周期タスクの形だけにします。

```c
void app_init(void);
void app_step_10ms(void);
void app_step_100ms(void);
void app_terminate(void);
```

可変ステップの `doStep(dt)` にアプリを直接晒しません。時刻同期の方式差（SIL Kit の分散仮想時刻 vs VEOS 側マスタ）は glue layer が吸収します。第8章の PI 制御が「100 Hz の周期タスク」として呼ばれていたのと同じ形です。

## 2. 自動生成のために準備するもの

揃えるのは3点セットです。

### (a) インターフェース辞書（正本）

上記の `interface.yaml`（または ARXML）。これが唯一の入力の正本です。

### (b) プラットフォーム別マッピング

信号とプラットフォーム側の名前の対応表を、プラットフォームごとに1ファイルずつ持ちます。

```yaml
# signal_map_silkit.yaml（例）
mappings:
  - signal: TargetSpeed
    topic: "Control/TargetSpeed"
    type: float
  - signal: MotorVoltage
    topic: "Control/MotorVoltage"
    type: float
```

```yaml
# signal_map_veos.yaml（例）
mappings:
  - signal: TargetSpeed
    fmu_variable: TargetSpeed
    value_reference: 0
    causality: input
  - signal: MotorVoltage
    fmu_variable: MotorVoltage
    value_reference: 2
    causality: output
```

バスを使う場合は、DBC 由来のバスマッピングもここに置きます。アプリ本体には持ち込みません。

### (c) コードテンプレート（プラットフォームごとに1つ）

生成器（Python + Jinja2 など）が、(a) と (b) をテンプレートに流し込んで glue layer を吐き出します。

- **SIL Kit 向けテンプレート**：Participant 初期化、Publisher / Subscriber 登録、仮想時刻コールバックから `app_step_10ms()` を呼ぶ骨格。FMU Importer は使いません。ネイティブ Participant として参加します。
- **VEOS / FMU 向けテンプレート**：`fmi2Instantiate` / `fmi2SetReal` / `fmi2DoStep` / `fmi2GetReal` から同じ `app_step_10ms()` を呼ぶ骨格と、`modelDescription.xml` のテンプレート。SystemDesk の V-ECU ワークフローが使える環境では、そちらを優先します。

生成の流れはこうです。

![Glue Layer の自動生成フロー](images/generation-flow.svg)

```
interface.yaml + signal_map_<platform>.yaml
        ↓ 生成器（テンプレートに流し込む）
glue layer ソース（プラットフォーム別）
        ↓ コンパイル / パッケージ化
SIL Kit Participant 実行物 ／ FMU（.fmu）
```

図の読み方：左の入力3点（＋アプリ本体）だけを人が管理し、右の生成物は手で直しません。生成器には生成時チェック（未マッピング信号、型・単位の不一致、レンジ外の初期値）を持たせ、食い違いは実行時ではなく生成時にエラーで止めます。基盤を増やすときの作業は、マッピングとテンプレートの追加だけです。

**生成物は手で直さない。** 直したくなったらテンプレートかマッピングを直して再生成します。生成器とテンプレートはアプリ本体と一緒にバージョン管理します。

## 3. 設定の切り分け：4層に分ける

「プラットフォームを変えたらキャリブレーションまで変わった」という事故を防ぐため、設定は4層に分けます。

| 層 | 中身 | プラットフォームを変えたら |
|---|---|---|
| アプリ設定 | 制御パラメータ・適合値（Kp、Ki など） | 変わらない |
| インターフェース設定 | 信号マッピング、バスマッピング | 変わる（プラットフォーム別ファイル） |
| プラットフォーム設定 | ステップ幅、タスク配置、同期モード、ログ、実時間 / 仮想時間 | 変わる |
| テスト設定 | プラント選択、シナリオ、故障注入、合否基準 | 変わらない（同じテストを別基盤で流すのが目的） |

テスト設定がプラットフォーム不変であることが、この設計の価値そのものです。同じシナリオ・同じ合否基準を SIL Kit でも VEOS でも流せるからこそ、「別々のプラットフォームで評価する」意味が生まれます。

## 4. 時間同期とマルチレート

- **時間同期は実行基盤が支配します。** SIL Kit では分散仮想時刻同期が全体を支配し、Importer / Participant はステップ許可を受けて「入力投入 → ステップ実行 → 出力 publish」を行います。FMI 側がマスターになるのではありません。VEOS でも同様に、基盤側のマスタが時間を進めます。glue layer は「許可された分だけ `app_step_xxx()` を呼ぶ」受け身の立場に徹します。
- **マルチレートはタスク単位で扱います。** 10 ms タスクと 100 ms タスクが混ざる場合、glue layer は各周期の呼び出し回数を数えて、該当する `app_step_xxx()` だけを呼びます。アプリ側に「今何 ms 経ったか」を計算させません。
- **入力の保持則を意識します。** Co-Simulation では、通信ポイントで受け取った入力は次の通信ポイントまで一定値に保持されます（[第5章](05-parameters-and-io.md)のゼロ次ホールド）。制御周期と通信ステップの関係は、プラットフォーム設定として明示します。

## 5. 注意点

### 移植できるのは原則 ASW まで

BSW / RTE / OS に強く依存するコードは、プラットフォームごとにエミュレーション側が変わります。その境界を Port 定義の段階で明示しておきます。「この信号は ASW の Port、あの処理は BSW エミュレーションに任せる」という線引きが曖昧なまま自動生成を始めると、生成物の責務が崩れます。

### バスの扱いを最初に決める

信号レベルで足りるテストから始めるなら、バス層は後回しで構いません。ただし「後でバスが必要になる」ことが分かっているなら、Port を信号用とバス用の2層にしておくだけで、後からの手戻りが大きく減ります。FMI-LS-BUS のようなバス対応の仕組みは、必要になった時点で検討します。

### プラットフォーム間の結果一致を CI で担保する

同じ入力ベクトルを SIL Kit 版と VEOS 版に流し、出力が許容誤差内かを自動チェックします。これがないと「両対応」はすぐ形骸化します。第8章のテストハーネス（シナリオ＋合否判定）の考え方を、そのままプラットフォーム間の回帰テストに使えます。

## 6. 部品ごとの FMU 化判断チェック

新しい部品をこの設計に載せるときの、簡易チェックです。

| 問い | Yes なら |
|---|---|
| その部品は SIL Kit ネイティブで動いているか？ | そのままネイティブ Participant として使う。FMU 化しない |
| その部品を VEOS / 他ツールでも使いたいか？ | FMU 化（または V-ECU 化）を検討する |
| その部品をブラックボックスで納品する必要があるか？ | FMU 化する |
| その部品はプラント / 環境モデルか？ | FMU 化が第一候補（交換可能性が FMI の価値） |
| バス表現（CAN フレーム等）がテストに必須か？ | 信号レベルの FMU だけでは足りない。バス層の扱いを別途決める |

## 7. 実践：SIL Kit FMU Importer で環境を作る（プラント FMU の参加手順）

ここまでの設計で「プラントだけ FMU Importer 経由」と書いた部分の、具体的な構築手順です。第8章のモータプラント FMU を SIL Kit のシミュレーションに参加させる場面を例にします。制御ソフトはネイティブ Participant のまま、という前提は変わりません。

> この節の手順は Vector 公式の [sil-kit-fmu-importer](https://github.com/vectorgrp/sil-kit-fmu-importer) の README（2026-11-30 時点）に基づいています。**後半の BEV サンプルは、SIL Kit 5.0.8 ＋ FMU Importer 1.8.1（.NET 10）の実機環境で実際に動かして検証済みです**（結果は「SIL Kit 実機での検証結果」を参照）。要件（.NET のバージョン等）は更新されることがあるので、実施時は公式 README の最新版を確認してください。

### 全体の構成

```
sil-kit-registry（最初に起動しておく）
    ↕  silkit://localhost:8500（デフォルト）
[ FmuImporter ] ── MotorPlant.fmu を Participant として参加させる
[ 制御ソフト ] ── ネイティブ Participant（u を publish、ω を subscribe）
[ sil-kit-system-controller ] ── 同期対象 Participant を列挙して開始
```

Importer はヘッドレスなツールで、対話操作はなく、起動時に渡す設定ファイルだけで振る舞いが決まります。

### 手順 1：準備するもの

| もの | 備考 |
|---|---|
| SIL Kit のリリースパッケージ | registry と system-controller が含まれる（GitHub の vectorgrp/sil-kit から取得） |
| SIL Kit FMU Importer | ビルド済みのポータブルパッケージが配布されている。実行には .NET Runtime（README 現行版では .NET 10）が必要。自分でビルドも可能 |
| 参加させたい FMU | **Co-Simulation 型のみ対応**（Importer はソルバを持たない）。FMI 2.0 / 3.0 両対応。第8章の MotorPlant は FMI 2.0 CS なので対象になる |

### 手順 2：SIL Kit Registry を起動する

Importer の起動前に、到達可能な Registry が動いている必要があります。

```bash
./sil-kit-registry --listen-uri 'silkit://0.0.0.0:8500'
```

Registry の URI を Importer 側の設定で指定しない場合、デフォルトの `silkit://localhost:8500` が使われます。

### 手順 3：Importer の設定ファイルを作る（任意だが実務ではほぼ必須）

`-c` で渡す YAML で、パラメータの上書き、変数名と Topic の対応付け、ステップサイズを指定します。

```yaml
# motor_plant_importer.yaml（例）
Version: 2
StepSize: 10000000          # ステップサイズ [ns]（この例では 10 ms）
Parameters:
  - VariableName: J         # FMU のパラメータ名
    Value: 0.01             # デフォルト値を上書き
VariableMappings:
  - VariableName: u              # FMU の入力変数
    TopicName: MotorVoltage      # SIL Kit 上の Topic 名（省略時は変数名がそのまま Topic 名）
    # Transformation で係数・オフセット変換や型変換も指定できる
```

既定のマッピングは、**Input → DataSubscriber、Output / Independent → DataPublisher、Topic 名 ＝ 変数名** です。したがって相手 Participant と変数名が一致している単純な構成なら設定ファイルなしでも動きますが、名前を変えたい場合や、同名 Topic が衝突する場合（`Namespace` / `Instance` での切り分け、または VariableMappings での改名）は、このファイルで吸収します。これは第2節の「プラットフォーム別マッピング」を Importer の流儀で書いたものにあたります。

あわせて、SIL Kit 側の設定ファイル（デフォルトは `Config.silkit.yaml`、Importer は `-s` で指定）には Registry の URI と `Logging` セクションを用意します。Importer のログは SIL Kit のロガー経由で出るため、Logging の指定がないと出力が見えません。

### 手順 4：Importer を起動する

```bash
./FmuImporter -f ./MotorPlant.fmu -c ./motor_plant_importer.yaml -p MotorPlant
```

- `-f`（FMU のパス）が唯一の必須オプションです
- `-p` は Participant 名（デフォルトは `sil-kit-fmu-importer`）。次の手順で System Controller に列挙する名前と一致させます
- 同期モードは `--time-sync-mode` で `synchronized`（デフォルト）/ `unsynchronized` を選べます。同期の主導権はあくまで SIL Kit の仮想時刻同期側にあります（第4節）

起動すると Importer が内部で Participant を作り、設定された Registry に接続します。

### 手順 5：System Controller で同期シミュレーションを開始する

同期モードで回す場合は、参加する Participant の名前を列挙して System Controller を起動します。

```bash
./sil-kit-system-controller "MotorPlant" "ControlSoftware"
```

あとは相手側 Participant（制御ソフト、テストハーネス）を起動すれば、Importer 経由のプラントとネイティブな制御ソフトが、同じ仮想時刻のうえで協調して動きます。これが結論部で述べた「公式想定の併用構成」の実物です。

### つまずきポイント

- **Model Exchange 型 FMU は参加させられない**：Importer はソルバを持たず CS 専用です。FMU を用意する側で CS として書き出してください
- **Topic 名の衝突**：複数の FMU を参加させると変数名由来の Topic が衝突しがちです。VariableMappings での改名が第一選択で、`Namespace` / `Instance` は切り分け用です（公式 README でも性能への影響に触れられています）
- **PythonFMU 製 FMU が読み込めない**：Importer は FMU 内の Python コードを実行するため、`LD_PRELOAD` で libpython を指定して Importer を起動しないと読み込めないことがあります。実機検証で実際に踏んだつまずきです。C で書いた FMU では不要です
  ```bash
  # libpython の場所を確認（例：.../lib/libpython3.12.so）
  find "$(python3 -c 'import sysconfig; print(sysconfig.get_config_var("LIBDIR"))')" -name 'libpython*.so*'
  LD_PRELOAD=<上のパス> ./FmuImporter -f ./fmu/BevPlant.fmu -c ./bev_importer.yaml -p BevPlant
  ```
- **ログが見えない**：SIL Kit 設定に Logging セクションがないと Importer の出力が出ません。エラーは Error レベルに1件出るので、まずここを確認します
- **FMU の読み込みが遅い**：`--persist` で展開済み FMU を保持し、次回 `--use-persisted` で再利用できます

### この節の実践編：簡易 BEV サンプルで通しで作る

ここからは、上記の手順を **簡易 BEV（電気自動車）プラント** のサンプルで具体化します。サンプル一式は [`examples/appendix_bev_silkit/`](../examples/appendix_bev_silkit/) にあります。

![BEV サンプルを SIL Kit で動かす構成](images/bev-silkit.svg)

作るものは3つだけです。

| 作るもの | ファイル | 役割 |
|---|---|---|
| BEV プラント FMU | `bev_plant.py` → `BevPlant.fmu` | 縦運動＋バッテリ SOC の最小プラント（PythonFMU、FMI 2.0 CS） |
| Importer の設定 | `bev_importer.yaml` / `Config.silkit.yaml` | Topic 対応付け、ステップサイズ、パラメータ |
| Driver Participant | `driver_participant.cpp`（骨格） | トルクシナリオの publish と、車速・SOC の subscribe・表示 |

残り（SIL Kit 本体、Registry、System Controller、FMU Importer）は既存ツールで、作りません。

### 変更前後：何が変わり、何が変わらないか

第8章の SILS（FMPy マスタ構成）から、この BEV サンプルの SIL Kit 構成へ移すときの差分です。

| 観点 | 変更前（第8章型） | 変更後（SIL Kit 型） | 変わらないもの |
|---|---|---|---|
| マスタ役 | 自作 Python スクリプト（FMPy） | SIL Kit の仮想時刻同期＋Importer | ― |
| データ交換 | 同一プロセス内の関数呼び出し | Participant 間の Pub/Sub（プロセス間） | 信号の意味・単位・周期 |
| FMU ファイル | `MotorPlant.fmu` を FMPy が読む | `BevPlant.fmu` を Importer が読む | **FMU の作り方と中身の作法**（第6・8章と同一） |
| 入力の与え方 | スクリプトが `setReal` で直接投入 | Driver Participant が Topic に publish | 入力シナリオの形（時刻→値の表） |
| 結果の観測 | スクリプト内の変数・グラフ | subscribe した Participant の表示・ログ | 合否判定の考え方（期待値との照合） |

つまり移行で書き換えるのは「マスタと接続」だけで、FMU という部品の作り方はそのまま持ち越せます。これが第6〜8章で FMU を先に学んだことの効き目です。

### BEV プラントの中身

モデルは2本の式だけです。

```
駆動力      F = torque_req × 減速比(8.0) / 車輪半径(0.32 m)
加速度      a = (F − 転がり抵抗 − 空気抵抗) / 車両質量(1500 kg)
電力        P = F × 車速（駆動時は効率 0.90 で割り、回生時は 0.70 を掛ける）
SOC の変化  dSOC/dt = −P / バッテリ容量(40 kWh)
```

| 種別 | 名前 | 単位 | 説明 |
|---|---|---|---|
| 入力 | `torque_req` | Nm | モータトルク要求。負値で回生ブレーキ |
| 出力 | `vehicle_speed` | m/s | 車速 |
| 出力 | `soc` | % | バッテリ残量 |
| 出力 | `distance` | m | 走行距離 |
| パラメータ | `mass` / `capacity_kwh` / `soc_init` | kg / kWh / % | デフォルト 1500 / 40 / 80 |

FMU の内部では通信ステップを 10 ms 以下に刻んで積分しているので、通信ステップを変えても軌跡が大きく変わりません（第5章の「通信ステップは積分ステップではない」の実践）。

### 再現手順（チェックポイント付き）

**Step 0：FMU 単体で事前検証する（SIL Kit に載せる前に必ず）**

```bash
uv run --with pythonfmu python examples/appendix_bev_silkit/build.py
uv run --with fmpy python examples/appendix_bev_silkit/run_fmpy.py
```

`run_fmpy.py` は、SIL Kit 側の Driver と同じトルクシナリオ（0-8 s：+250 Nm、8-18 s：+15 Nm、18-23 s：−120 Nm、23-30 s：0 Nm）を FMPy マスタで流すスクリプトです。✅ チェック：下の「結果の見方」の期待値表と一致すること。ここで合わないなら、問題は FMU 側にあります。SIL Kit 側を触る前に直してください。

**Step 1〜5：SIL Kit 側を組む**

前半の手順 1〜5（準備 → Registry 起動 → 設定ファイル → Importer 起動 → System Controller 起動）をそのまま使います。このサンプルでの対応は：

- Importer の対象 FMU：`examples/appendix_bev_silkit/fmu/BevPlant.fmu`
- Importer の設定：`-c bev_importer.yaml`（StepSize は 10 ms = `10000000` ns、Topic は TorqueRequest / VehicleSpeed / BatterySoc / TripDistance に改名）
- Participant 名：`-p BevPlant` とし、System Controller の列挙は `"BevPlant" "Driver"` にする
- Driver Participant：`driver_participant.cpp` の骨格を SIL Kit の C++ API でビルドしたもの

✅ チェック（起動順序）：Registry → Importer と Driver（接続完了のログ）→ System Controller の順で、時刻が進み始めること。

### 結果の見方

期待値は Step 0 の事前検証での実測です（通信ステップ 10 ms）。

| 時刻 | 車速 [km/h] | SOC [%] | 距離 [m] | 読み方 |
|---|---|---|---|---|
| 8 s（加速終了） | 114.5 | 79.38 | 129 | 250 Nm で約 115 km/h まで加速。SOC は 0.62 ポイント消費 |
| 18 s（巡航終了） | 110.7 | 79.29 | 442 | 15 Nm では走行抵抗にわずかに負けて緩やかに減速 |
| 23 s（回生終了） | 69.9 | **79.47** | 567 | −120 Nm で減速し、**SOC が 0.18 ポイント回復**（回生が見える） |
| 30 s（惰行終了） | 65.1 | 79.47 | 698 | トルク 0 なので SOC は不変、抵抗だけで減速 |

見るべきポイントは絶対値より **符号と転換点** です：

- トルクが正の間は SOC が減り続け、回生フェーズでのみ SOC が増える
- 車速の増減はトルクの符号転換（8 s / 18 s / 23 s）に遅れなく追随する
- SIL Kit 上の値は、この表と **±数 km/h・±0.1 ポイント程度** に収まるのが目安。入力投入のタイミングが1ステップずれると軌跡がわずかにずれるため、完全一致は求めません。桁や符号が違う場合は次の節の対象です

### SIL Kit 実機での検証結果

2026-11-30 に、SIL Kit 5.0.8 ＋ FMU Importer 1.8.1（.NET 10）の環境でこの BEV サンプルを実際に動かし、仮想時間 30 秒を走らせました。Driver Participant から Step 0 と同じトルクシナリオを流した結果は次のとおりです。

| 時刻 | 車速 [km/h] | SOC [%] | 距離 [m] | 期待値（FMPy）との差 |
|---|---|---|---|---|
| 8 s（加速終了） | 114.3 | — | — | −0.2 km/h（期待 114.5） |
| 30 s（惰行終了） | 65.0 | 79.47 | 697 | −0.1 km/h・±0・−1 m（期待 65.1・79.47・698） |

回生フェーズの SOC 回復も **+0.181 ポイント** で、期待値（+0.18）と一致しました。

差分は開始時の 1 ステップ遅れ（最初の通信ポイントで入力がまだ届いていない）に由来するもので、想定内のずれです。上の「±数 km/h・±0.1 ポイント程度」という目安より、実際はさらに小さく収まりました。これで、この節の手順は実機で裏付けられたものになりました。

### バグがあったときの修正オペレーション

原則は2つ。**① 疑う順番は「FMU 単体 → 設定 → 接続 → 相手 Participant」**（Step 0 で切り分け済みなら FMU は無罪）。**② 直すのは正本・設定・テンプレート側で、生成物や FMU を直接いじらない**。

| 症状 | 疑う層 | 確認方法 | 修正 |
|---|---|---|---|
| Importer が起動直後に落ちる | 接続 | Registry が起動しているか、URI（デフォルト `silkit://localhost:8500`）が一致しているか | Registry を先に起動する。URI は `Config.silkit.yaml` 側で揃える |
| 時刻が進まない | 同期 | System Controller の列挙名と各 Participant 名（`-p`）が一致しているか | 名前を一致させて再起動 |
| 車速がずっと 0 | 接続（Topic） | Importer 設定の `TopicName` と Driver 側の Topic 名が一致しているか。変数名が `modelDescription.xml` と一致しているか | `bev_importer.yaml` の VariableMappings を直す（FMU は作り直さない） |
| 車速が約 3.6 倍／3.6 分の 1 になる | 設定（単位） | FMU は m/s、表示側が km/h 前提（または逆）になっていないか | VariableMappings の `Transformation` で `Factor: 3.6` のような線形変換を入れる。どちら側の単位に統一するかは Port Interface の正本で決める |
| SOC が減らない／パラメータが効かない | 設定（パラメータ） | `Parameters` の `VariableName` の綴りが FMU のパラメータ名と一致しているか | 設定ファイルを直す。FMU のデフォルト値自体を変えたい場合だけ `bev_plant.py` を直して再ビルド |
| 事前検証（FMPy）と軌跡が大きくずれる | 設定（ステップ） | Importer の `StepSize`（ns 単位。10 ms = `10000000`）と Driver のステップ周期が一致しているか | 両方を 10 ms に揃える。入力は通信ポイント間ホールドされる（ゼロ次ホールド）ので、周期が違うと別シナリオになる |
| FMU が読み込めないと怒られる | FMU | Co-Simulation 型か（Importer は ME 型不可・ソルバなし）。PythonFMU 製の場合は実行環境に Python があるか。`LD_PRELOAD` で libpython を指定しているか（上の「つまずきポイント」参照） | CS で書き出し直す／実行環境に Python を用意する。PythonFMU 製なら `LD_PRELOAD=<libpython のパス>` を付けて Importer を起動する |

修正後の再確認は、直した層だけをやり直すのではなく、**Step 0（単体）→ Importer 起動 → 全体実行** の順に短く回します。全体でしか再現しない問題に見えても、実際は設定1行のことが多いので、全体実行の前に単体で期待値表と照合する癖を付けるのが実務では効きます。

### 実務での運用メモ

- **FMU の差し替え**：プラント側の改修は「FMU を再ビルドしてファイルを差し替え、Step 0 の期待値表を更新」が1セット。Importer 設定と Driver は無変更で済むのが、この構成の狙いです
- **設定の版管理**：`bev_importer.yaml` と `Config.silkit.yaml` は FMU 本体と一緒にバージョン管理します。「どの FMU × どの設定で回したか」が再現条件そのものです
- **回帰チェック**：期待値表（車速・SOC・距離の4点）をそのまま合否基準にして、FMU や設定を変えるたびに Step 0 と全体実行で照合します。第8章のテストハーネスの考え方を、プラットフォーム側の運用に持ち込む形です

## 8. マルチプラットフォーム FMU を作る（1つの .fmu で複数 OS に対応する）

第7節までの話は「制御ソフトをどう複数基盤で動かすか」でした。ここでは FMU そのものの話をします。プラント FMU を Windows と Linux の両方で使いたいとき、FMU は作り直しになるのでしょうか。結論は **「モデルを作り直す必要はない。バイナリ部分だけをプラットフォームごとに用意し、1つの .fmu に同梱する」** です。

> この節は 2026-12-01 の調査に基づきます。出典は FMI 標準、CMake 公式ドキュメント、Reference FMUs、GitHub Actions 公式ドキュメント等です。ツール機能はバージョン依存なので、実施時は各ツールの最新版を確認してください。

### パッケージの構造：差は binaries/ だけ

```
BevPlant.fmu（ZIP）
├─ modelDescription.xml   ← インターフェース定義。1つだけ。OS共通
└─ binaries/
    ├─ linux64/  BevPlant.so    ← FMI 2.0 の Linux 用
    └─ win64/    BevPlant.dll   ← FMI 2.0 の Windows 用
```

FMI 3.0 ではフォルダ名が `x86_64-linux`、`x86_64-windows` のようなプラットフォームタプルになります。公式の Reference FMUs は、1つの .fmu に6プラットフォーム分のバイナリを同梱している実例です。実行側ツールは自分の OS に対応するフォルダのバイナリを探して読み込むため、そこに対象 OS 用が無ければロードに失敗します。

### 作り方：方法は7つ、使い分けが肝心

| 方法 | 概要 | 同一マシンで完結するか |
|---|---|---|
| A. 各 OS でネイティブビルド | 実機・VM・CI の OS 別ランナーでそれぞれビルド | 別々のマシン／ランナーが必要 |
| B. クロスコンパイル | Linux 上で MinGW-w64 を使って Windows 用 DLL をビルド（CMake 公式が Linux→Windows のツールチェーンファイル例を掲載）。aarch64-linux 等もクロスで可 | **Linux ホスト → Windows は完結可** |
| C. WSL2 / Docker / VM | Windows ホスト上で WSL2 や Docker コンテナを Linux ビルド環境として使う | **Windows ホスト → Linux は完結可** |
| D. macOS 向けに osxcross 等 | 技術的には可能だが、macOS SDK は利用者が自己調達しなければならず、非 Mac での利用はライセンス面でグレー。macOS VM も Apple 製ハードウェア上でのみ許諾 | **現実的には不可**。Mac 実機か CI の macOS ランナーでネイティブビルドする |
| E. ソースコード FMU | `sources/` に C/C++ ソースを同梱し、受け手側でビルドする（FMI 3.0 では `buildDescription.xml` が標準化） | バイナリの心配は消えるが、受け手にビルド環境が必要。知財の都合でソースを出せない場合は使えない |
| F. モデリングツールの書き出し機能 | Simulink は既定で現プラットフォームのみだが、Windows＋WSL2 で Linux バイナリ付き FMU を出す公式機能がある。Dymola 2022〜は Windows 版から Linux 用のクロス書き出しに対応。OpenModelica は書き出し対象プラットフォームを選択可 | ツール依存 |
| G. PythonFMU の場合 | プリビルドの Win64 / Linux64 両対応バイナリが既定で入るため、1回のビルドで両対応になる。ただし実行側に互換 Python が必要（第7節の LD_PRELOAD の件も参照） | ほぼ完結可（実行環境の Python 依存は別途） |

### 中心の問い：同一マシンで完結できるか

- **Windows x86_64 ⇄ Linux x86_64（車載 SILS の主ケース）は、同一マシンで完全に完結できます**。Linux ホストは B、Windows ホストは C を使います。
- **macOS だけが例外**です。D の理由で、macOS は実機か CI の macOS ランナーで作るのが現実解です。
- ただし **「ビルド完結 ≠ 検証完結」** です。クロスで作ったバイナリは、そのマシンでは実行して確かめられません。作れたことと動いたことは別々に確認する必要があります。

### 1つの .fmu への同梱手順と注意点

1. 各プラットフォームでバイナリをビルドする（A〜C のいずれかで）
2. `modelDescription.xml` は1つだけ用意する。FMI 2.0 と 3.0 を1つの .fmu に混在させることはできません
3. `binaries/<プラットフォーム>/` に各バイナリを置き、ZIP 化して `.fmu` にする
4. **GUID（FMI 2.0）/ instantiationToken（FMI 3.0）を全プラットフォームで同一に固定する**。プラットフォームごとに別々に書き出して統合すると識別子がずれて失敗する報告があります
5. 各プラットフォームで実際に読み込んで動かす（第7節 Step 0 の事前検証を OS ごとに回す）

### 実務の推奨構成

開発中のイテレーションは同一マシン（B または C）で回し、**リリース品は CI の OS 別マトリクスビルド**で作ります。GitHub Actions には ubuntu / windows / macos のホストランナーが揃っており、OS 別ジョブでネイティブビルド＋その場で実行検証し、統合ジョブで単一の `modelDescription.xml` と全バイナリを1つの .fmu に ZIP 化する、という構成が筋です。Linux バイナリは、対象環境の最古の glibc に合わせたコンテナでビルドするのが実務上の注意点です。

## 9. 実践：XCP＋A2L でソフトウェア内部の変数を計測する

ここまでの構成で SILS が回るようになると、次の壁は「観測」です。バス（CAN 等）や Pub/Sub に流れる信号は外から受動的に見えますが、タスクの中間値やグローバル変数のような**内部変数は、そのままでは見えません**。内部変数には「出口」を別途用意する必要があり、その標準的な出口が XCP（ASAM MCD-1 XCP）＋A2L（ASAM MCD-2 MC）です。実 ECU の適合（キャリブレーション）で使われてきた仕組みを、そのまま仮想環境に持ち込む考え方です。

### 仕組みの要点

- **XCP スレーブ**（計測対象側に組み込む小さなサーバ）が、メモリアドレス指定で変数の読み書きに応じる。プロトコル自体はアドレスしか知らない
- **A2L** が「変数名 → アドレス・型・換算式」の対応表。計測ツール（マスタ）は A2L を解釈して名前で計測できる
- 読み方は2通り。**Polling**（マスタが都度 UPLOAD で読む。計装不要だがタスク非同期）と、**DAQ**（スレーブ側のイベント＝計装点に結びついた周期送信。タスクと同期した時系列が取れるが、イベント呼び出しの計装が要る）
- 仮想環境ではトランスポートは XCP on Ethernet が通常形態。FMU 経由では **FMI-LS-XCP**（FMU が XCP サービスを内蔵する Layered Standard、A2L は `extra/org.fmi-standard.fmi-ls-xcp/` に同梱）が標準化されている

部品は OSS で揃います。スレーブは Vector 公式の **XCPlite**（MIT、C/C++、XCP on Ethernet 専用）、マスタは Python の **pyxcp**（マスタ専用）＋**pya2ldb**（A2L 解析）で、DAQ 記録までスクリプト化できます。自作が要るのは「アプリ変数の登録とイベント計装」「仮想時刻を DAQ クロックへ供給するグルー」「FMU 化時の manifest と設定変数」の3点です。

### 最小構成での実測（単体プログラム）

SIL 環境に載せる前に、最小構成で実測しました。対象は XCPlite のサンプル `hello_xcp`（1 ms 周期のメインループを持つ小さな C プログラム）で、そのグローバル変数を pyxcp マスタから計測しています（XCPlite commit `52c3d13`、pyxcp 0.30.6、pya2ldb 1.0.360、Python 3.12.16、gcc 13.3.0）。

| 検証項目 | 結果 |
|---|---|
| CONNECT | 成功。maxCto=248、maxDto=1024、identifier=`hello_xcp_V2.3` |
| A2L 解決 | サーバがランタイム生成した A2L を解析し、9 個の MEASUREMENT を名前→アドレス解決できた |
| Polling | 0.2 秒間隔・16 サンプルで `global_counter` が 68597 → 71398 と増加するのを確認 |
| DAQ | イベント `mainloop` に3変数を割り当て、5.04 秒で **4644 サンプル**を記録。間隔は平均 **1.077 ms**（min 1.007 / max 3.407 ms）でメインループ周期 1 ms と整合。`global_counter` はサンプルごとにちょうど +1 |
| 換算 | `outside_temperature` は raw 50 一定、A2L の COMPU_METHOD で物理値 −5 °C に換算された |

つまり「バスに一切出していないグローバル変数」が、名前を指定するだけでタスク周期に同期した時系列として取れました。これが XCP＋A2L の実力です。

### タイムスタンプの留保（実測で確認）

DAQ のタイムスタンプは、**スレーブの DAQ クロック由来であり、自動では仮想時刻になりません**。今回の実測でも XCPlite 自身の単調クロック（1 ns 単位、32 bit で約4.29 秒周期の壁時計系）でした。FMI-LS-XCP の仕様にも「タイムスタンプ＝シミュレーション時刻」の規定はなく、整合は実装依存です。SILS で仮想時刻と揃えるには、スレーブへ仮想時刻を供給するグルーが設計ポイントになります。SIL Kit では XCPlite の公式デモ（`examples/silkit_demo`）がその一例で、Participant ごとに XCP サーバを立てる方式／共有メモリ＋単一サーバで A2L を自動マージする方式の2通りと、`use_simulated_time` によるタイムスタンプ源の切替（計測ツール側の Simulation 同期設定と両輪）が示されています。

なお、この節の実測は単体プログラムでの検証であり、SIL Kit や仮想時刻環境での実測ではありません。

### つまずきポイント（最小構成の実測から）

| つまずき | 対処 |
|---|---|
| 接続前の A2L が 0 バイトのスタブで、解析に使えない | ランタイム生成方式では初回 CONNECT で A2L が確定する。確定後のファイルを使う |
| A2L の解析で AML が無いとエラーになる | A2L が include する `XCP_104.aml` を A2L と同じ場所に置く |
| pyxcp の API が同梱サンプルと食い違う（バージョン差） | config の指定方法と `with` 句の要否は、使うバージョンの API に合わせて書き直す |
| 検証環境の制約で UDP が通らないことがある | 今回の検証環境（サンドボックス）ではサーバ→クライアント方向の UDP 送信が OS に拒否されたため、TCP で代替して全項目を検証した。通常環境で UDP のままで通るかは未検証 |

## まとめ

- アプリ本体は1つ、プラットフォーム非依存に保つ
- 内部変数の計測は XCP＋A2L が本命。バスに流れていない値も、スレーブと A2L の「出口」を用意すれば測れる（DAQ のタイムスタンプを仮想時刻に合わせるグルーは別途設計する）
- 正本は Port Interface（信号辞書 / ARXML）。FMI は出力形式の一つ
- glue layer はプラットフォームごとに自動生成する。SIL Kit 向けはネイティブ、VEOS 向けは FMU
- 設定はアプリ / インターフェース / プラットフォーム / テストの4層に分ける
- 同じテストを複数基盤で流し、結果一致を CI で担保する
- マルチプラットフォーム FMU は binaries/ の差で吸収する。Win ⇄ Linux は同一マシンで完結できるが、macOS は実機か CI の macOS ランナーで作る

この形なら、メインチャットでの調査結論（「SIL Kit 単体のための FMU 化は冗長」「プラントは FMU、制御ソフトはネイティブの併用が公式想定」）と、複数プラットフォーム対応の要求が、矛盾なく両立します。

---
[トップへ](../README.md)
