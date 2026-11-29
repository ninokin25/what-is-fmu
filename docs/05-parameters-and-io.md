# 第5章: 入出力とパラメータ

FMU を「動かす」から「使いこなす」へ。この章では、パラメータの変更、入力信号の与え方、そして Co-Simulation の通信ステップが結果にどう効くかを扱います。

## この章で学ぶこと

- パラメータ (parameter) の変更方法と、設定可能範囲の確認
- 入力信号を時刻列として与える方法
- 通信ステップについての重要な誤解: 「通信ステップ = 積分ステップ」ではない
- 通信ステップが本当に効く場所: 入力のゼロ次ホールド

## パラメータを変える

BouncingBall には2つのパラメータがあります（[第2章](02-anatomy-of-fmu.md)の `modelDescription.xml` で確認できます）。

| 名前 | 意味 | 既定値 |
|---|---|---|
| `g` | 重力加速度 [m/s²] | -9.81 |
| `e` | 反発係数（跳ね返りで速度が何倍になるか） | 0.7 |

FMPy では `start_values` で初期化時に渡します。

```python
res = simulate_fmu("BouncingBall.fmu", start_values={"e": 0.9}, ...)
```

反発係数 e を変えると、1回目の跳ね返りの頂点は理論上 e² × 初期高さ になります。サンプルの実行結果:

```
e=0.9: first bounce peak h = 0.817 m (theory: e^2 = 0.81 m)
e=0.5: first bounce peak h = 0.253 m (theory: e^2 = 0.25 m)
```

ほぼ理論通りです。なお `e` には `modelDescription.xml` で **0.5 〜 1.0 の範囲**が宣言されていて、範囲外（例: 0.3）を渡すと FMU 自身がエラーを返します。パラメータには「変えられる範囲」がある、というのも実務では大事な確認事項です。

パラメータにはもう1つ種類があります。`variability="tunable"` のパラメータは実行中の変更が可能で、キャリブレーション（適合）作業で使われます。BouncingBall の `e` は `fixed` なので、変更できるのは初期化時だけです。

## 入力信号を与える

入力を持つ FMU の例として、Reference FMUs の **Feedthrough** を使います。これは「入力をそのまま出力する」だけの FMU で、各データ型の入出力が揃っています。ここでは `Float64_continuous_input` → `Float64_continuous_output` を使います。

FMPy では、入力を「時刻 + 信号列」の構造化配列で渡します。

```python
t = np.arange(0.0, 1.0, 0.01)
inp = np.zeros(len(t), dtype=[("time", np.float64),
                              ("Float64_continuous_input", np.float64)])
inp["time"] = t
inp["Float64_continuous_input"] = np.sin(2 * np.pi * t)
res = simulate_fmu("Feedthrough.fmu", fmi_type="CoSimulation",
                   step_size=0.01, input=inp,
                   output=["Float64_continuous_output"])
```

正弦波を入れたら正弦波が出てきます。ただし数値で比べると、最大で約 0.03 の差があります。「そのまま出すだけなのに、なぜ？」——答えは次の節の通信ステップにあります。

（実行時に他の型の入力について `missing input` の警告が出ます。未指定の入力には開始値が使われる、という意味で、動作に問題はありません。）

## 通信ステップの正体

Co-Simulation で呼び出し側が決めるのは **通信ステップ**（communication step）です。ここに、よくある誤解があります。

> 通信ステップを細かくすれば、計算精度が上がるはず

サンプルで確かめてみましょう。BouncingBall を CS で、通信ステップ 0.1 s と 0.001 s で実行して軌道を比べると:

```
(a) BouncingBall CS: max |h(step=0.1) - h(step=0.001)| = 0.00e+00
```

**まったく同じ**です。理由は[第4章](04-me-vs-cs.md)の通り、CS では積分は FMU 内蔵ソルバの仕事であり、内部では通信ステップより細かく刻んでいるからです。通信ステップは「何秒分まとめて計算させるか」と「どの頻度で入出力を交換するか」を決めるもので、積分の細かさではありません。

では通信ステップは何に効くのか。**入力信号の渡し方**です。入力は通信ステップの間、一定値に保持されます（ゼロ次ホールド）。Feedthrough に正弦波を異なるサンプリング間隔で与えた結果:

```
(b) Feedthrough input sampling vs true sine:
    dt=0.2  : max error = 0.1909
    dt=0.05 : max error = 0.0335
    dt=0.01 : max error = 0.0314
```

dt=0.2 s では階段状になった入力が元の正弦波から大きくずれます（`result.png` の右図）。前節で dt=0.01 でも約 0.03 の差が残ったのは、このホールドの影響です。

SILS の設計に引きつけると、こうなります。

- プラントモデルの内部精度は FMU 側の責任。通信ステップでは改善しない
- ただし ECU の制御周期や信号の更新周期と通信ステップの関係は、結果の妥当性に直結する
- 複数 FMU の連成（[第7章](07-two-fmu-cosim.md)）では、FMU 間のデータ交換も通信ステップごとにしか起きないため、ここが精度の支配要因になる

## 動かしてみよう

```bash
uv run python examples/ch05_parameters_and_io/run.py
```

## 演習

1. `g` を -1.62（月面の重力）に変えて、落下と跳ね返りの様子がどう変わるか確認してみましょう。
2. Feedthrough への入力を正弦波からステップ信号（t<0.5 で 0、t>=0.5 で 1）に変え、出力がどの時刻で切り替わるか見てみましょう。

<details>
<summary>演習2のヒント</summary>

入力の切り替わりは通信ステップの境界でしか FMU に伝わりません。dt を粗くすると、切り替わりのタイミングのずれが大きくなることが確認できるはずです。

</details>

---
次へ: [第6章: 自作FMUを作る](06-build-your-fmu.md)
