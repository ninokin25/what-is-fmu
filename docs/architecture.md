# サンプル全体アーキテクチャ

このチュートリアルで作るサンプルの全体図です。緑の部品が「チュートリアルで作る部分」で、それぞれ対応する章を示しています。グレーの部品は既存ツール・提供物で、作りません。

![サンプル全体アーキテクチャ](images/architecture.svg)

図のソースは [images/architecture.puml](images/architecture.puml)（PlantUML）です。再生成するには:

```bash
plantuml -tsvg docs/images/architecture.puml
```

## その他の図

- [学習ロードマップ](images/roadmap.svg)：章を進めるごとに作れる部品が増えていく様子（README 冒頭にも掲載）
- [FMU の中身](images/fmu-contents.svg)：.fmu パッケージの内部構成（[第2章](02-anatomy-of-fmu.md)）
- [モータ制御SILS のデータフロー](images/sils-dataflow.svg)：第8章の信号の流れと周期（[第8章](08-mini-sils.md)）
- [複数プラットフォーム対応のアーキテクチャ](images/multi-platform.svg)：1つのECUソフトを SIL Kit / VEOS 等で評価する層構造（[付録](appendix-multi-platform.md)）
- [Glue Layer の自動生成フロー](images/generation-flow.svg)：Port Interface の正本から各基盤向けアダプタを生成する流れ（[付録](appendix-multi-platform.md)）
- [BEV サンプルを SIL Kit で動かす構成](images/bev-silkit.svg)：FMU Importer 経由で BEV プラント FMU を参加させる構成と1ステップの流れ（[付録](appendix-multi-platform.md) 第7節）

## 部品と章の対応

| 部品 | 種別 | 対応する章 | 実装場所 |
|---|---|---|---|
| Reference FMUs の実行 | 提供 FMU を使う | [第3章](03-run-first-fmu.md)〜[第5章](05-parameters-and-io.md) | `examples/ch03_bouncing_ball/` ほか |
| 一次遅れプラント FMU (FirstOrderLag) | 自作 FMU | [第6章](06-build-your-fmu.md) | `examples/ch06_build_fmu/` |
| P 制御コントローラ FMU (PController) | 自作 FMU | [第7章](07-two-fmu-cosim.md) | `examples/ch07_two_fmu_cosim/` |
| マスタ（連成の実行役） | 自作コード | [第7章](07-two-fmu-cosim.md) | `examples/ch07_two_fmu_cosim/run.py` |
| モータプラント FMU (MotorPlant) | 自作 FMU | [第8章](08-mini-sils.md) | `examples/ch08_mini_sils/` |
| 制御ソフトウェア（PI 制御） | テスト対象ソフト | [第8章](08-mini-sils.md) | `examples/ch08_mini_sils/run.py` 内 |
| テストハーネス | 自作コード | [第8章](08-mini-sils.md) | `examples/ch08_mini_sils/run.py` 内 |

## 読み方

- 第3〜5章は、提供 FMU を FMPy の `simulate_fmu` で実行し、「使う側」の基本を身につけます
- 第6章で FMU を作る側に回り、第7章でマスタを自作して複数 FMU を連成させます
- 第8章では、プラント FMU・マスタ・制御ソフトウェア・テストハーネスを組み合わせて SILS の完成形にします。実務の SILS でも、この4つの部品の分担は基本的に同じです
