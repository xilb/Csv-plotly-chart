"""Plotly.js 静态版无头浏览器测试。

运行：pytest tests/test_static_smoke.py
依赖：playwright + chromium（pip install playwright && playwright install chromium）。
"""
import os
import re
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "docs" / "index.html").as_uri()


@pytest.fixture(scope="module")
def page():
    if Path("/tmp/pw-libs/usr/lib/x86_64-linux-gnu").exists():
        os.environ["LD_LIBRARY_PATH"] = "/tmp/pw-libs/usr/lib/x86_64-linux-gnu"
    with pw.sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        pg = browser.new_page(viewport={"width": 1600, "height": 1000})
        pg.goto(URL)
        yield pg
        browser.close()


def make_csv(tmp_path, name, content, encoding="utf-8"):
    path = tmp_path / name
    path.write_bytes(content.encode(encoding))
    return path


def upload(page, csv):
    page.evaluate("()=>{window.__readyMs=0;}")
    page.set_input_files("#file", str(csv))
    page.wait_for_function("()=>window.__readyMs>0")


def wait_render(page, previous):
    page.wait_for_function(f"()=>window.__plotlyRendered>{previous}")


def chart_state(page):
    return page.evaluate("""()=>{
      const g=document.getElementById('chart');
      return {traces:g.data.map(t=>({name:t.name,type:t.type,yaxis:t.yaxis,shape:t.line.shape,points:t.x.length})),
              xaxis:g.layout.xaxis,yaxis:g.layout.yaxis,yaxis2:g.layout.yaxis2};
    }""")


def test_basic_upload_and_local_plotly(page, tmp_path):
    csv = make_csv(tmp_path, "a.csv", "time,a,b\n2026-01-01 00:00:00,2,3\n2026-01-01 00:00:01,4,6\n", "utf-8")
    upload(page, csv)
    state = chart_state(page)
    assert len(state["traces"]) == 2
    assert all(t["type"] == "scatter" for t in state["traces"])
    assert state["xaxis"]["rangeslider"]["visible"] is True
    assert page.evaluate("()=>Plotly.version") == "4.4.0"
    assert page.locator("#err").inner_text() == ""


def test_controls_wait_for_plotly_loading(page, tmp_path):
    csv = make_csv(tmp_path, "slow.csv", "Timestamp,value\n121426 11:28:53:433,1\n121426 11:28:54:433,2\n")
    context = page.context.browser.new_context()
    slow_page = context.new_page()
    try:
        slow_page.goto(URL)
        slow_page.evaluate("""()=>{const original=loadScript;loadScript=async(...args)=>{
          await new Promise(resolve=>setTimeout(resolve,400));return original(...args);};}""")
        slow_page.set_input_files("#file", str(csv))
        slow_page.wait_for_selector("#cfg", state="visible")
        slow_page.select_option("#xsel", label="Timestamp")
        slow_page.wait_for_function("()=>window.__readyMs>0")
        assert slow_page.locator("#err").inner_text() == ""
    finally:
        context.close()


def test_gbk_chinese_headers(page, tmp_path):
    csv = make_csv(tmp_path, "gbk.csv", "时间,温度,压力\n1,20,30\n2,21,31\n", "gbk")
    upload(page, csv)
    assert "gb18030" in page.inner_text("#meta")
    page.locator("#yPicker summary").click()
    assert "温度" in page.inner_text("#cols")


def test_column_toggle_and_x_axis(page, tmp_path):
    csv = make_csv(tmp_path, "b.csv", "t,a,b,c\n1,1,2,3\n2,2,4,6\n", "utf-8")
    upload(page, csv)
    assert len(chart_state(page)["traces"]) == 3
    page.locator("#yPicker summary").click()
    previous = page.evaluate("()=>window.__plotlyRendered")
    page.locator('#cols input[value="2"]').uncheck()
    wait_render(page, previous)
    assert len(chart_state(page)["traces"]) == 2
    previous = page.evaluate("()=>window.__plotlyRendered")
    page.select_option("#xsel", "t")
    wait_render(page, previous)
    assert chart_state(page)["xaxis"]["type"] == "linear"


def test_time_and_category_axes(page, tmp_path):
    csv = make_csv(
        tmp_path, "axes.csv",
        "time,stage,value\n2026-01-01 00:00:00,A,2\n2026-01-01 00:00:01,B,4\n",
    )
    upload(page, csv)
    previous = page.evaluate("()=>window.__plotlyRendered")
    page.select_option("#xsel", label="time")
    wait_render(page, previous)
    assert chart_state(page)["xaxis"]["type"] == "date"
    previous = page.evaluate("()=>window.__plotlyRendered")
    page.select_option("#xsel", label="stage")
    wait_render(page, previous)
    state = chart_state(page)
    assert state["xaxis"]["type"] == "category"
    assert state["xaxis"]["rangeslider"]["visible"] is False


def test_industrial_timestamp_format(page, tmp_path):
    csv = make_csv(
        tmp_path, "industrial-time.csv",
        "Timestamp,valve,flow\n121426 11:28:53:433,0,12000\n"
        "121426 11:28:53:453,1,12100\n121426 11:28:54:033,0,12200\n"
        "121426 11:29:53:433,1,12300\n",
    )
    upload(page, csv)
    previous = page.evaluate("()=>window.__plotlyRendered")
    page.select_option("#xsel", label="Timestamp")
    wait_render(page, previous)
    first_x = page.evaluate("()=>document.getElementById('chart').data[0].x[0]")
    assert first_x == "2026-12-14T11:28:53.433"
    tick_text = page.locator("#chart .xaxislayer-above .xtick text").all_text_contents()
    assert any(re.search(r"\d{2}:\d{2}:\d{2}\.\d{3}", text) for text in tick_text)
    drag = page.locator("#chart .nsewdrag").bounding_box()
    page.mouse.move(drag["x"] + 3, drag["y"] + drag["height"] / 2)
    page.wait_for_selector("#chart .hoverlayer .legendtitletext", timeout=10000)
    hover_text = page.locator("#chart .hoverlayer .legendtitletext").text_content()
    assert re.fullmatch(r"11:28:53\.\d{3}", hover_text)


def test_plain_numbers_in_ticks_and_hover(page, tmp_path):
    csv = make_csv(
        tmp_path, "numbers.csv",
        "Timestamp,flow,setpoint\n121426 11:28:53:433,0,0\n"
        "121426 11:28:54:433,18005.6,18000\n121426 11:28:55:433,30000,30000\n",
    )
    upload(page, csv)
    previous = page.evaluate("()=>window.__plotlyRendered")
    page.select_option("#xsel", label="Timestamp")
    wait_render(page, previous)
    tick_text = page.locator("#chart .yaxislayer-above .ytick text").all_text_contents()
    assert "15000" in tick_text
    assert not any(re.search(r"\d+k", text) for text in tick_text)
    drag = page.locator("#chart .nsewdrag").bounding_box()
    page.mouse.move(drag["x"] + drag["width"] / 2, drag["y"] + drag["height"] / 2)
    page.wait_for_selector("#chart .hoverlayer .legend", timeout=10000)
    hover_text = page.locator("#chart .hoverlayer").text_content()
    assert "18005.6" in hover_text and "18000" in hover_text
    assert "18.0056k" not in hover_text and "18k" not in hover_text


def test_binary_and_analog_series_use_separate_axes(page, tmp_path):
    csv = make_csv(
        tmp_path, "dual.csv",
        "time,valve,flow\n2026-01-01 00:00:00,0,0\n"
        "2026-01-01 00:00:01,1,12000\n2026-01-01 00:00:02,0,24000\n",
    )
    upload(page, csv)
    state = chart_state(page)
    by_name = {t["name"]: t for t in state["traces"]}
    assert by_name["valve"]["yaxis"] == "y2"
    assert by_name["valve"]["shape"] == "hv"
    assert by_name["flow"]["yaxis"] == "y"
    assert state["yaxis2"]["title"]["text"] == "数字量"
    assert list(state["yaxis2"]["range"]) == [0, 1]

    previous = page.evaluate("()=>window.__plotlyRendered")
    page.locator("#splitBinary").uncheck()
    wait_render(page, previous)
    state = chart_state(page)
    assert all(t["yaxis"] == "y" for t in state["traces"])
    assert state["yaxis"]["title"]["text"] == "值"


def test_compact_column_picker(page, tmp_path):
    csv = make_csv(tmp_path, "picker.csv", "time,alpha,beta\n2026-01-01 00:00:00,2,3\n2026-01-01 00:00:01,4,6\n")
    upload(page, csv)
    assert not page.locator("#cols").is_visible()
    assert "2" in page.inner_text("#ySummary")
    page.locator("#yPicker summary").click()
    page.locator("#colSearch").fill("alph")
    assert page.locator("#cols label:visible").count() == 1
    assert "alpha" in page.locator("#cols label:visible").inner_text()


def test_preview_load_more(page, tmp_path):
    csv = make_csv(tmp_path, "big.csv", "t,v\n" + "".join(f"{i},{i}\n" for i in range(250)))
    upload(page, csv)
    page.locator("#previewBox summary").click()
    assert page.locator("#preview tbody tr").count() == 100
    page.locator("#more").click()
    assert page.locator("#preview tbody tr").count() == 200


def test_empty_file_reports_error(page, tmp_path):
    csv = make_csv(tmp_path, "empty.csv", "")
    page.set_input_files("#file", str(csv))
    page.wait_for_function("()=>document.getElementById('err').textContent.length>0")
    assert "为空" in page.inner_text("#err")


def test_selection_persists_for_same_file(page, tmp_path):
    csv = make_csv(tmp_path, "persist.csv", "t,a,b\n1,2,3\n2,4,6\n")
    upload(page, csv)
    previous = page.evaluate("()=>window.__plotlyRendered")
    page.select_option("#xsel", "t")
    wait_render(page, previous)
    upload(page, csv)
    assert page.locator("#xsel").input_value() == "t"


def test_png_export(page, tmp_path):
    csv = make_csv(tmp_path, "export.csv", "t,v\n1,2\n2,4\n")
    upload(page, csv)
    data_url = page.evaluate("()=>Plotly.toImage(document.getElementById('chart'),{format:'png',width:640,height:360,scale:1})")
    assert data_url.startswith("data:image/png;base64,")
    assert len(data_url) > 5000


def test_large_file_downsampling_and_webgl(page, tmp_path):
    csv = make_csv(tmp_path, "large.csv", "t,v\n" + "".join(f"{i},{i}\n" for i in range(50005)))
    upload(page, csv)
    state = chart_state(page)
    assert state["traces"][0]["points"] <= 50000
    assert state["traces"][0]["type"] == "scattergl"
    assert state["xaxis"]["rangeslider"]["visible"] is False
    assert "降采样" in page.inner_text("#meta")
