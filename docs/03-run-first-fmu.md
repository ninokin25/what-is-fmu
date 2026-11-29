# 第3章 はじめてのFMU実行

## 学ぶこと

- FMPy を使って FMU を実行する基本手順
- シミュレーション結果の読み取りとグラフ化

## 使うもの

- [FMPy](https://github.com/CATIA-Systems/FMPy)：Python から FMU を実行するためのライブラリ
- BouncingBall.fmu：Modelica Association の公式 Reference FMUs に含まれる、跳ねるボールのモデル（FMI 3.0、Co-Simulation）

BouncingBall は、ボールが重力で落下して地面で跳ね返るだけの単純なモデルです。変数は高さ `h` と速度 `v` の2つだけなので、最初の実行題材に最適です。

## 実行

リポジトリのルートで次を実行します（環境構築がまだの場合は README の手順を先に行ってください）。

```bash
uv run python examples/ch03_bouncing_ball/run.py
```

初回は Reference FMUs のアーカイブを自動でダウンロードし、`examples/ch03_bouncing_ball/fmu/` に `BouncingBall.fmu` を取り出してから実行します。

実行結果の例：

```text
steps: 751, t: 0.0..3.0
h: max=1.000 min=0.000, final h=0.0000, v=0.0000
plot saved: examples/ch03_bouncing_ball/result.png
```

## コードの読み方

`examples/ch03_bouncing_ball/run.py` の中心は次の部分です。

```python
from fmpy import simulate_fmu

res = simulate_fmu(
    fmu_path,
    start_time=0.0,
    stop_time=3.0,
    output=["h", "v"],
)
```

`simulate_fmu` は FMPy の便利関数で、FMU の読み込み、初期化、ステップ実行、終了処理までをまとめて行います。戻り値は時刻 `time` と、指定した出力変数の時系列です。

内部で起きていることを分解すると、FMI の基本的な呼び出し順序が見えてきます。

1. FMU をインスタンス化する
2. 初期値を設定し、初期化モードに入る／出る
3. 時刻を刻みながらステップを進める（CS の場合は `doStep`）
4. 各ステップで出力変数の値を取得する
5. 終了処理をしてインスタンスを解放する

この順序は、どのツールで FMU を扱っても共通です。第7章で自作マスタを書くときに、この流れを自分のコードで再現します。

## 結果を確認する

生成される `result.png` を見ると、高さ `h` が放物線を描きながら減衰していく様子が分かります。ボールが地面（h=0）に着くたびに跳ね返り、反発でエネルギーを失うため、跳ねる高さが少しずつ低くなります。

## 演習

1. `stop_time` を 10.0 に変えて実行し、最終的にボールがどうなるか確認する
2. 出力変数に `v` だけを指定して実行し、結果の列がどう変わるか見る
3. （発展）`simulate_fmu` の代わりに `fmpy` コマンドライン（`uv run fmpy simulate ...`）でも実行してみる

<details>
<summary>演習1の確認ポイント</summary>

時間を延ばすと跳ね返りの高さはどんどん小さくなり、やがて地面に張り付いた状態（h=0、v=0）に落ち着きます。
</details>

## 次へ

BouncingBall は Co-Simulation の FMU でした。次章では Model Exchange との違いを実行して比較します。

→ [第4章 ME と CS の違い](04-me-vs-cs.md)
