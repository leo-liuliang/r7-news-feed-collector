import pytest
from openpyxl import load_workbook

from r7_collector.export import export_xlsx


def test_country_sheets_types_and_literal_formulas(tmp_path):
    path = tmp_path / 'countries.xlsx'
    export_xlsx([{'country':'BR','seller':'=HYPERLINK("bad")','sales':20,'postcode':'00123'},
                 {'country':'CO','seller':'Shop','sales':30,'postcode':'01001'}], path, 'country')
    workbook = load_workbook(path)
    assert workbook.sheetnames == ['BR','CO']
    assert workbook['BR']['B2'].data_type == 's'
    assert workbook['BR']['C2'].value == 20
    assert workbook['BR']['D2'].value == '00123'
    assert workbook['BR'].freeze_panes == 'B2'
    workbook.close()


def test_long_text_refused_before_existing_file_changes(tmp_path):
    path = tmp_path / 'existing.xlsx'
    path.write_bytes(b'existing deliverable')
    with pytest.raises(ValueError, match='Excel cannot preserve'):
        export_xlsx([{'description':'x'*32768}], path)
    assert path.read_bytes() == b'existing deliverable'
