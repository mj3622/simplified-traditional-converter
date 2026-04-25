# 简繁转换助手

一个用于 TXT / EPUB 文件的繁体转简体 CLI 工具，支持批量选择、进度显示、保留原格式输出，并在转换成功后按需清理源文件。

## Features

- 支持 `.txt` 和 `.epub` 文件繁体转简体。
- 固定使用项目内 `input/` 和 `output/`，不依赖终端当前工作目录。
- 支持按编号选择文件，支持 `0` 全部转换、逗号/空格分隔和范围选择。
- EPUB 转换时只处理文本类内容，保留原有资源文件和压缩包结构。
- 输出文件重名时自动追加后缀，避免覆盖已有结果。
- 转换成功后默认删除源文件，也可以在 CLI 中选择保留。
- 使用 Rich 提供表格、选择界面和进度条展示。

## Tech Stack

| Area | Technology |
|---|---|
| Language | Python 3.10+ |
| CLI UI | Rich |
| Simplified / Traditional Conversion | OpenCC |
| Encoding Detection | charset-normalizer |
| EPUB Processing | Python zipfile |
| Testing | pytest |

## Getting Started

### Prerequisites

- Python 3.10+
- pip

### Installation

```bash
git clone https://github.com/mj3622/simplified-traditional-converter.git
cd simplified-traditional-converter
python -m pip install -e ".[dev]"
```

如果只运行工具，不需要安装测试依赖：

```bash
python -m pip install -e .
```

### Run Locally

```bash
python main.py
```

程序会自动创建并使用以下目录：

```text
simplified-traditional-converter/
├── input/    # 放入待转换的 .txt / .epub 文件
└── output/   # 保存转换后的文件
```

即使从其他目录执行，也会以 `main.py` 所在目录作为项目根目录：

```bash
python /path/to/simplified-traditional-converter/main.py
```

## Usage

1. 将待转换的 `.txt` 或 `.epub` 文件放入 `input/`。
2. 启动程序：

```bash
python main.py
```

3. 根据编号选择要转换的文件。

支持的选择方式：

```text
0              # 全部转换
1,3,5          # 使用英文逗号选择
1，3，5        # 使用中文逗号选择
1 3 5          # 使用空格选择
2-5            # 选择 2 到 5
1, 3 5-8，10   # 混合使用
```

4. 选择转换成功后是否保留源文件。
   - 默认：不保留，转换成功后删除 `input/` 中的源文件。
   - 如果转换失败，源文件不会被删除。

## Output

- 转换结果会写入 `output/`。
- 默认保持原文件名。
- 如果输出文件已存在，会自动追加后缀，例如：

```text
book.epub
book_1.epub
book_2.epub
```

## Project Structure

```text
simplified-traditional-converter/
├── input/                    # 输入目录
├── output/                   # 输出目录
├── main.py                   # 主入口，负责定位项目根目录
├── pyproject.toml            # 项目配置与依赖
├── src/convert_assistant/
│   ├── cli.py                # CLI 交互、进度条和文件选择
│   ├── converter.py          # TXT / EPUB 转换逻辑
│   └── paths.py              # 输入输出路径与重名处理
└── tests/                    # pytest 测试
```

## Testing

```bash
python -m pytest -q
```

当前测试覆盖：

- TXT 编码识别与转换。
- EPUB 文本转换与资源保留。
- 文件选择语法解析。
- 输出文件重名处理。
- 输入目录文件扫描。

## Limitations

- 当前固定转换方向为繁体到简体。
- EPUB 主要转换 XHTML、HTML、XML、NCX、OPF 等文本类文件。
- 对编码异常或结构损坏的文件，会尽量处理；失败时保留源文件并输出错误信息。
- 大文件转换速度取决于本地机器性能和 EPUB 文件大小。

## License

本项目基于 MIT License 开源，详情请查看 [LICENSE](LICENSE) 文件。
