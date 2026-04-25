from __future__ import annotations

import sys
import termios
import tty
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn, TimeRemainingColumn
from rich.prompt import Confirm, Prompt
from rich.table import Table

from .converter import ConversionResult, TraditionalToSimplifiedConverter, safe_remove_source, scan_supported_files
from .paths import ensure_io_dirs, unique_output_path

console = Console()


def console_main() -> None:
    """Entrypoint for installed script.

    When installed as a console script there is no nearby main.py, so this falls back to
    the current working directory. For the required fixed project layout, prefer
    running `python main.py`; main.py passes its own directory explicitly.
    """
    run(project_root=Path.cwd())


def run(project_root: Path) -> None:
    console.clear()
    project_root = project_root.resolve()
    input_dir, output_dir = ensure_io_dirs(project_root)

    console.print(
        Panel.fit(
            "[bold cyan]简繁转换助手[/bold cyan]\n"
            "将 input 中的 TXT / EPUB 繁体内容转换为简体，并输出到 output。",
            border_style="cyan",
        )
    )
    console.print(f"[dim]项目目录：[/dim]{project_root}")
    console.print(f"[dim]输入目录：[/dim]{input_dir}")
    console.print(f"[dim]输出目录：[/dim]{output_dir}\n")

    files = scan_supported_files(input_dir)
    if not files:
        console.print("[yellow]input 文件夹中没有可转换的 .txt 或 .epub 文件。[/yellow]")
        return

    show_file_table(files)
    selected_files = ask_file_selection(files)
    if not selected_files:
        console.print("[yellow]未选择任何文件，已退出。[/yellow]")
        return

    keep_source = ask_keep_source()
    results = convert_selected_files(selected_files, output_dir, keep_source)
    print_summary(results, keep_source)


def show_file_table(files: list[Path]) -> None:
    table = Table(title="可转换文件", show_lines=False)
    table.add_column("编号", justify="right", style="cyan", no_wrap=True)
    table.add_column("文件名", style="white")
    table.add_column("类型", justify="center", style="green")
    table.add_column("大小", justify="right", style="magenta")

    for index, file_path in enumerate(files, start=1):
        table.add_row(str(index), file_path.name, file_path.suffix.lower(), format_size(file_path.stat().st_size))

    console.print(table)


def ask_file_selection(files: list[Path]) -> list[Path]:
    while True:
        raw = Prompt.ask("请输入要转换的编号；支持逗号/空格分隔、范围 2-5；输入 0 转换全部")
        raw = raw.strip()
        if raw == "0":
            return files

        try:
            indexes = parse_selection(raw, len(files))
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            continue

        if indexes:
            return [files[index - 1] for index in indexes]
        console.print("[red]请选择至少一个文件。[/red]")


def parse_selection(raw: str, max_index: int) -> list[int]:
    if not raw.strip():
        raise ValueError("输入不能为空。")

    indexes: list[int] = []
    for token in selection_tokens(raw):
        if token == "0":
            return list(range(1, max_index + 1))

        if "-" in token:
            range_indexes = parse_range_token(token, max_index)
            for index in range_indexes:
                if index not in indexes:
                    indexes.append(index)
            continue

        if not token.isdigit():
            raise ValueError(f"无效编号：{token}")
        index = validate_index(int(token), max_index)
        if index not in indexes:
            indexes.append(index)

    return indexes


def selection_tokens(raw: str) -> list[str]:
    normalized = raw.replace("，", ",").replace("、", ",")
    return [token for token in normalized.replace(",", " ").split() if token]


def parse_range_token(token: str, max_index: int) -> list[int]:
    parts = token.split("-")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"无效范围：{token}")
    if not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError(f"无效范围：{token}")

    start = validate_index(int(parts[0]), max_index)
    end = validate_index(int(parts[1]), max_index)
    if start > end:
        raise ValueError(f"范围起点不能大于终点：{token}")
    return list(range(start, end + 1))


def validate_index(index: int, max_index: int) -> int:
    if index == 0:
        raise ValueError("编号 0 只能单独表示全部转换，不能与其他编号或范围组合。")
    if index < 1 or index > max_index:
        raise ValueError(f"编号超出范围：{index}")
    return index



def ask_keep_source() -> bool:
    choices = ["不保留源文件（默认，转换成功后删除）", "保留源文件"]
    if sys.stdin.isatty() and sys.stdout.isatty():
        selected = arrow_select("请选择转换成功后如何处理源文件", choices, default_index=0)
        return selected == 1
    return Confirm.ask("转换成功后是否保留源文件？", default=False)


def arrow_select(title: str, choices: list[str], default_index: int = 0) -> int:
    index = default_index

    def render() -> None:
        console.print(f"\n[bold]{title}[/bold] [dim](↑/↓ 选择，Enter 确认)[/dim]")
        for choice_index, choice in enumerate(choices):
            prefix = "➜" if choice_index == index else " "
            style = "cyan bold" if choice_index == index else "white"
            console.print(f"[{style}]{prefix} {choice}[/{style}]")

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        # 使用 cbreak 而不是 raw：raw 会关闭终端输出处理，导致 Rich 输出的
        # 换行不再自动回到行首，切换选项时出现“阶梯状”错位。
        tty_set_cbreak(fd)
        console.clear()
        while True:
            console.clear()
            render()
            char = sys.stdin.read(1)
            if char in ("\r", "\n"):
                console.clear()
                return index
            if char == "\x03":
                console.clear()
                raise KeyboardInterrupt
            if char == "\x1b":
                sequence = sys.stdin.read(2)
                if sequence == "[A":
                    index = (index - 1) % len(choices)
                elif sequence == "[B":
                    index = (index + 1) % len(choices)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def tty_set_cbreak(fd: int) -> None:
    """Enter cbreak mode with compatibility across Python versions."""
    if hasattr(tty, "cfmakecbreak"):
        mode = termios.tcgetattr(fd)
        tty.cfmakecbreak(mode)
        termios.tcsetattr(fd, termios.TCSADRAIN, mode)
    else:
        tty.setcbreak(fd)


def convert_selected_files(files: list[Path], output_dir: Path, keep_source: bool) -> list[ConversionResult]:
    converter = TraditionalToSimplifiedConverter()
    results: list[ConversionResult] = []

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    )

    with progress:
        task = progress.add_task("准备转换", total=len(files))
        for source in files:
            destination = unique_output_path(output_dir, source.name)
            progress.update(task, description=f"转换中：{source.name}")
            try:
                converter.convert_file(source, destination)
                if not keep_source:
                    safe_remove_source(source)
                results.append(ConversionResult(source=source, destination=destination, success=True))
            except Exception as exc:  # noqa: BLE001 - CLI needs to summarize all file failures.
                if destination.exists():
                    destination.unlink(missing_ok=True)
                results.append(ConversionResult(source=source, destination=destination, success=False, error=str(exc)))
            finally:
                progress.advance(task)

    return results


def print_summary(results: list[ConversionResult], keep_source: bool) -> None:
    success_count = sum(result.success for result in results)
    failure_count = len(results) - success_count
    console.print()
    console.print(Panel.fit(f"完成：成功 {success_count} 个，失败 {failure_count} 个", border_style="green" if failure_count == 0 else "yellow"))

    if success_count:
        table = Table(title="成功文件")
        table.add_column("源文件")
        table.add_column("输出文件")
        table.add_column("源文件处理")
        for result in results:
            if result.success:
                table.add_row(result.source.name, str(result.destination), "已保留" if keep_source else "已删除")
        console.print(table)

    failures = [result for result in results if not result.success]
    if failures:
        table = Table(title="失败文件", border_style="red")
        table.add_column("源文件")
        table.add_column("原因")
        for result in failures:
            table.add_row(result.source.name, result.error or "未知错误")
        console.print(table)
        sys.exit(1)


def format_size(size: int) -> str:
    units = ["B", "KB", "MB", "GB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{size} B"
