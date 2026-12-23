import pytest

from callout_reader.parts import PartsError, load_parts


def save(tmp_path, text, name="parts.csv", encoding="utf-8"):
    path = tmp_path / name
    path.write_bytes(text.encode(encoding))
    return path


def test_the_item_column_is_found_by_its_header(tmp_path):
    parts = load_parts(save(tmp_path, "Part Number,Item No.,Description\nA-100,1,Bolt\nA-200,2,Washer\n"))
    assert parts.columns == ["Part Number", "Item No.", "Description"]
    assert [(r.item, r.cells) for r in parts.rows] == [
        ("1", ["A-100", "1", "Bolt"]),
        ("2", ["A-200", "2", "Washer"]),
    ]


@pytest.mark.parametrize("header", ["Item", "ITEM NO", "Ref. No.", "No.", "Key", "Callout", "Pos", "Index", "#"])
def test_the_usual_names_for_the_item_column(tmp_path, header):
    assert load_parts(save(tmp_path, f"Description,{header}\nBolt,7\n")).items == ["7"]


def test_a_list_with_no_item_header_uses_the_first_column_of_whole_numbers(tmp_path):
    parts = load_parts(save(tmp_path, "Name,Where,Qty\nBolt,1,4\nWasher,2,4\n"))
    assert parts.items == ["1", "2"]


def test_title_rows_above_the_header_and_blank_rows_are_skipped(tmp_path):
    parts = load_parts(save(tmp_path, "Figure 12. Axle\n\nItem,Description\n1,Bolt\n\n,,\n2,Nut\n"))
    assert parts.columns == ["Item", "Description"]
    assert parts.items == ["1", "2"]


def test_a_file_saved_by_excel_on_windows_loads(tmp_path):
    parts = load_parts(save(tmp_path, "Item;Benennung\r\n1;Dichtring Ø 12\r\n", encoding="cp1252"))
    assert parts.rows[0].cells == ["1", "Dichtring Ø 12"]


def test_a_utf8_file_with_a_byte_order_mark_loads(tmp_path):
    assert load_parts(save(tmp_path, "\ufeffItem,Name\n1,Bolt\n")).columns == ["Item", "Name"]


def test_items_are_compared_the_way_they_are_printed(tmp_path):
    parts = load_parts(save(tmp_path, "Item,Name\n01,Bolt\n(2),Nut\n3.,Pin\n12a,Shim\n"))
    assert parts.items == ["1", "2", "3", "12A"]


def test_an_item_with_several_rows_is_listed_once(tmp_path):
    parts = load_parts(save(tmp_path, "Item,Name\n1,Bolt to serial 500\n1,Bolt from serial 501\n2,Nut\n"))
    assert parts.items == ["1", "2"]
    assert len(parts.rows) == 3


def test_a_row_without_an_item_number_is_kept(tmp_path):
    parts = load_parts(save(tmp_path, "Item,Name\n1,Bolt\n,Kit of all gaskets\n"))
    assert [r.item for r in parts.rows] == ["1", ""]
    assert parts.items == ["1"]


def test_short_rows_are_filled_and_long_rows_kept_whole(tmp_path):
    parts = load_parts(save(tmp_path, "Item,Name,Qty\n1,Bolt\n2,Nut,4,spare\n"))
    assert parts.columns == ["Item", "Name", "Qty", ""]
    assert [r.cells for r in parts.rows] == [["1", "Bolt", "", ""], ["2", "Nut", "4", "spare"]]


def test_a_list_without_item_numbers_says_which_headers_it_saw(tmp_path):
    with pytest.raises(PartsError, match=r"no item numbers.*Name, Colour"):
        load_parts(save(tmp_path, "Name,Colour\nBolt,black\n"))


def test_an_empty_file_says_so(tmp_path):
    with pytest.raises(PartsError, match="is empty"):
        load_parts(save(tmp_path, "\n\n"))


def test_an_excel_workbook_says_how_to_save_it(tmp_path):
    with pytest.raises(PartsError, match="Save As"):
        load_parts(save(tmp_path, "PK", name="parts.xlsx"))
