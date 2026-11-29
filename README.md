# what-is-fmu

FMU（Functional Mock-up Unit）初学者向けのチュートリアルです。

「FMUって何？」から始めて、章を追って手を動かすうちに、最後は小さな SILS（Software-in-the-Loop Simulation）を自分で組めるようになることを目指します。

## こんな人向け

- 車載・制御系のエンジニアで、FMU は未経験の人
- Simulink や Modelica でモデルは作ったことがあるが、FMU として書き出したことはない人
- Python の基礎（変数、関数、リスト程度）が分かる人

## 学習ロードマップ

![学習ロードマップ](docs/images/roadmap.svg)

## サンプル全体アーキテクチャ

![サンプル全体アーキテクチャ](docs/images/architecture.svg)

緑の部品がこのチュートリアルで作る部分です（対応する章つき）。詳しくは [アーキテクチャ図の説明](docs/architecture.md) を参照してください。

## 全体マップ

| 章 | テーマ | 内容 |
|---|---|---|
| [第1章](docs/01-what-is-fmu.md) | FMUとは何か | FMI という規格の目的と、なぜツール間でモデルを持ち回るのか |
| [第2章](docs/02-anatomy-of-fmu.md) | FMUの中身を解剖する | modelDescription.xml、変数の causality / variability |
| [第3章](docs/03-run-first-fmu.md) | はじめてのFMU実行 | FMPy で BouncingBall を動かす |
| [第4章](docs/04-me-vs-cs.md) | ME と CS の違い | Model Exchange と Co-Simulation を実行して比較 |
| [第5章](docs/05-parameters-and-io.md) | 入出力とパラメータ | 入力信号の与え方、ステップサイズと結果の関係 |
| [第6章](docs/06-build-your-fmu.md) | 自作FMUを作る | PythonFMU で簡単なモデルを FMU 化する |
| [第7章](docs/07-two-fmu-cosim.md) | 複数FMUの連成 | 自作マスタでプラントFMU＋コントローラFMUを回す |
| [第8章](docs/08-mini-sils.md) | 仕上げ：モータ制御SILS | プラントFMU＋制御ロジック＋テストハーネス＋合否判定 |

付録：[用語集](docs/glossary.md)／[1つのECUソフトを複数プラットフォームで評価する設計](docs/appendix-multi-platform.md)（実務編：SIL Kit / VEOS 対応の glue layer 自動生成）

## 環境構築

ツールの導入には [mise](https://mise.jdx.dev/) を、Python パッケージの管理には [uv](https://docs.astral.sh/uv/) を使います。バージョンはリポジトリ内の `mise.toml` と `uv.lock` で固定されているので、環境差で動かないということが起きにくくなっています。

```bash
# 1. mise をインストール（macOS / Linux）
curl https://mise.run | sh

# 2. リポジトリを clone
git clone https://github.com/ninokin25/what-is-fmu.git
cd what-is-fmu

# 3. mise.toml に従って uv を導入
mise install

# 4. 依存関係を同期（Python 3.12 と fmpy など）
uv sync
```

Windows の場合は mise の公式ドキュメントにある方法（winget / scoop 等）で mise を導入してください。

## サンプルの実行

```bash
# 第3章：BouncingBall FMU（FMI 3.0）を実行する
uv run python examples/ch03_bouncing_ball/run.py
```

初回実行時に、公式の Reference FMUs（Modelica Association）から BouncingBall.fmu を自動でダウンロードします。FMU ファイル自体はリポジトリに含めていません。

## ライセンス

このチュートリアルの文章とコードは MIT License です。
サンプルで使用する Reference FMUs は Modelica Association のライセンス（BSD 2-Clause 相当）に従います。
