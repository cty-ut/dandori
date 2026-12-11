"""Compare Dandori programs with formula results saved by desktop Excel."""

from decimal import Decimal
from pathlib import Path

import pytest

from dandori.api import Context, Source, run


FIXTURE_DIR = Path(__file__).parent / "data" / "excel_parity"
WORKBOOK = "excel-parity.xlsx"


def run_program(program):
    output = []
    errors = run(Source(program), Context(base_dir=FIXTURE_DIR, output=output.append))
    assert not errors, [(error.code, error.message) for error in errors]
    return output


@pytest.fixture(scope="module")
def excel_results():
    results = {}
    for sheet in ("数値", "日付"):
        names, values = run_program(
            f"「{WORKBOOK}」の「{sheet}」シートを読み込んで、照合とする。"
            "照合の計算を表示する。照合の結果を表示する。"
        )
        results[sheet] = dict(zip(names.split("、"), values.split("、"), strict=True))
    return results


@pytest.mark.parametrize("function, verb", [
    ("ROUNDDOWN", "切り捨てて"),
    ("ROUND", "四捨五入して"),
    ("ROUNDUP", "切り上げて"),
])
@pytest.mark.parametrize("name, value, digits", [
    ("正の中間値", "2.5", 0),
    ("負の中間値", "-2.5", 0),
    ("負の端数", "-1.1", 0),
    ("小数第1位の中間値", "-1.25", 1),
    ("小数第2位の中間値", "0.005", 2),
    ("十の位の中間値", "-125", -1),
])
def test_rounding_matches_excel(excel_results, function, verb, name, value, digits):
    # 段取りの丸めは整数への丸めなので、桁を指定した Excel の式は倍率を明示して比較する。
    scale = 10 ** abs(digits)
    if digits > 0:
        program = f"{value}×{scale}を{verb}、{scale}で割って表示する。"
    elif digits < 0:
        program = f"{value}÷{scale}を{verb}、{scale}を掛けて表示する。"
    else:
        program = f"{value}を{verb}表示する。"
    assert run_program(program) == [excel_results["数値"][f"{name} {function}"]]


@pytest.mark.parametrize("name, amount", [
    ("税額の端数", 1005),
    ("税額の負の端数", -1005),
    ("税額の境界", 1099),
    ("税額の整数", 1100),
])
def test_tax_matches_excel(excel_results, name, amount):
    [value] = run_program(f"{amount}円×10%を切り捨てて表示する。")
    assert Decimal(value.removesuffix("円").replace(",", "")) == Decimal(excel_results["数値"][name])


@pytest.mark.parametrize("name, verb", [("明細の合計", "合計して"), ("明細の平均", "平均して")])
def test_aggregates_match_excel(excel_results, name, verb):
    program = (
        f"「{WORKBOOK}」の「集計明細」シートを読み込んで、明細とする。"
        f"明細から金額が空欄でないものを絞り込んで、その金額を{verb}表示する。"
    )
    assert run_program(program) == [excel_results["数値"][name]]


@pytest.mark.parametrize("name, program", [
    ("平年の1月末", "2026年1月31日+1か月を表示する。"),
    ("うるう年の1月末", "2028年1月31日+1か月を表示する。"),
    ("月をさかのぼる", "2028年3月31日-1か月を表示する。"),
    ("うるう年の2月末", "2028年2月1日の月末を表示する。"),
    ("前月末", "期日は2028年3月15日-1か月とする。期日の月末を表示する。"),
])
def test_month_dates_match_excel(excel_results, name, program):
    assert run_program(program) == [excel_results["日付"][name]]


@pytest.mark.parametrize("name, expression", [
    ("休日と週末をまたぐ", "2026年8月12日+2会社営業日"),
    ("休日をさかのぼる", "2026年8月18日-2会社営業日"),
    ("休日から0日", "2026年8月13日+0会社営業日"),
    ("週末から1日", "2026年8月15日+1会社営業日"),
    ("休日から1日", "2026年8月13日+1会社営業日"),
])
def test_workday_matches_excel(excel_results, name, expression):
    program = f"暦の会社休日は「{WORKBOOK}」の「休日」シートとする。{expression}を表示する。"
    assert run_program(program) == [excel_results["日付"][name]]
