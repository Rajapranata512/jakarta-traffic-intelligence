from __future__ import annotations

import argparse
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd


NS = {
    "a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}

METRIC_NAMES = {
    "jumlah mc": "Jumlah MC",
    "jumlah lv": "Jumlah LV",
    "jumlah hv": "Jumlah HV",
    "jumlah kendaraan": "Jumlah Kendaraan",
    "vol smp": "VOL_SMP",
    "avg spd": "AVG_SPD",
}


def _column_to_index(label: str) -> int:
    value = 0
    for char in label:
        value = value * 26 + (ord(char.upper()) - 64)
    return value


def _clean_text(value: object) -> str:
    text = str(value or "").replace("\n", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _metric_name(raw_header: object) -> str:
    text = _clean_text(raw_header).lower()
    text = text.encode("ascii", "ignore").decode()
    text = text.replace("_", " ").replace(".", " ").replace("/", " ")
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith("vol"):
        return "VOL_SMP"
    if text.startswith("avg"):
        return "AVG_SPD"
    return METRIC_NAMES.get(text, _clean_text(raw_header))


def _normalize_direction(raw_direction: object) -> str:
    text = _clean_text(raw_direction).upper()
    if "INBOUND" in text:
        return "INBOUND"
    if "OUTBOUND" in text:
        return "OUTBOUND"
    return text


def _parse_datetime_parts(date_value: object, time_value: object) -> pd.Timestamp:
    date_ts = pd.to_datetime(_clean_text(date_value), errors="coerce")
    time_text = _clean_text(time_value)
    match = re.search(r"(\d{1,2})[:.](\d{2})", time_text)
    if match:
        hhmm = f"{int(match.group(1)):02d}:{match.group(2)}"
    else:
        fallback = re.match(r"^\s*(\d{1,2})\s*-\s*\d{1,2}\s*$", time_text)
        hhmm = f"{int(fallback.group(1)):02d}:00" if fallback else "00:00"
    return pd.to_datetime(f"{date_ts.date()} {hhmm}", errors="coerce")


def _cell_value(cell: ET.Element, shared_strings: list[str]) -> object:
    cell_type = cell.attrib.get("t")
    value_node = cell.find("a:v", NS)
    inline_node = cell.find("a:is", NS)
    if inline_node is not None:
        return "".join(node.text or "" for node in inline_node.iterfind(".//a:t", NS))
    if value_node is None:
        return ""
    raw_value = value_node.text or ""
    if cell_type == "s":
        return shared_strings[int(raw_value)]
    return raw_value


def _read_sheet_rows(source_path: Path) -> dict[int, dict[int, object]]:
    with ZipFile(source_path) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        rel_map = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
        sheets = workbook.find("a:sheets", NS)
        first_sheet = sheets.find("a:sheet", NS)
        sheet_rel = first_sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        sheet_path = "xl/" + rel_map[sheet_rel]

        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in shared_root.findall("a:si", NS):
                shared_strings.append(
                    "".join(node.text or "" for node in item.iterfind(".//a:t", NS))
                )

        sheet_root = ET.fromstring(archive.read(sheet_path))
        rows: dict[int, dict[int, object]] = {}
        for row in sheet_root.findall(".//a:sheetData/a:row", NS):
            row_idx = int(row.attrib["r"])
            row_cells: dict[int, object] = {}
            for cell in row.findall("a:c", NS):
                ref = cell.attrib.get("r", "")
                col_label = re.sub(r"\d", "", ref)
                if not col_label:
                    continue
                row_cells[_column_to_index(col_label)] = _cell_value(cell, shared_strings)
            rows[row_idx] = row_cells
        return rows


def extract_workbook_dataframe(source_path: str | Path) -> pd.DataFrame:
    rows = _read_sheet_rows(Path(source_path))
    row1 = rows.get(1, {})
    row2 = rows.get(2, {})
    row3 = rows.get(3, {})

    block_starts: list[int] = []
    for col_idx in sorted(row1):
        if col_idx < 3:
            continue
        if _clean_text(row1.get(col_idx)) and _metric_name(row3.get(col_idx)) == "Jumlah MC":
            block_starts.append(col_idx)

    blocks: list[dict[str, object]] = []
    for start_col in block_starts:
        location = _clean_text(row1.get(start_col))
        for offset in (0, 6):
            direction = _normalize_direction(row2.get(start_col + offset))
            headers = [_metric_name(row3.get(start_col + offset + inner)) for inner in range(6)]
            if not location or not direction or headers[0] != "Jumlah MC":
                continue
            blocks.append(
                {
                    "location": location,
                    "direction": direction,
                    "start_col": start_col + offset,
                    "headers": headers,
                }
            )

    records: list[dict[str, object]] = []
    for row_idx in sorted(idx for idx in rows if idx >= 4):
        current_row = rows[row_idx]
        if not current_row.get(1) or not current_row.get(2):
            continue
        timestamp = _parse_datetime_parts(current_row.get(1), current_row.get(2))
        if pd.isna(timestamp):
            continue

        for block in blocks:
            record = {
                "datetime": timestamp,
                "location": block["location"],
                "direction": block["direction"],
            }
            has_numeric = False
            for offset, header in enumerate(block["headers"]):
                raw_value = current_row.get(block["start_col"] + offset, "")
                numeric = pd.to_numeric(raw_value, errors="coerce")
                record[header] = numeric
                has_numeric = has_numeric or not pd.isna(numeric)
            if has_numeric:
                records.append(record)

    if not records:
        raise ValueError("Workbook tidak menghasilkan record apa pun.")

    frame = pd.DataFrame.from_records(records)
    frame = frame.sort_values(["datetime", "location", "direction"]).reset_index(drop=True)
    return frame


def location_to_filename(location: str) -> str:
    name = _clean_text(location)
    name = re.sub(r"[^0-9A-Za-z]+", "_", name).strip("_")
    return f"{name}.csv"


def export_import_results(
    frame: pd.DataFrame,
    data_dir: str | Path = "data",
    export_road_csv: bool = False,
    road_dir_name: str = "imported_roads",
) -> dict[str, object]:
    data_path = Path(data_dir)
    data_path.mkdir(parents=True, exist_ok=True)

    master_path = data_path / "master_traffic.csv"
    frame.to_csv(master_path, index=False)

    written_roads = 0
    road_output_dir = data_path / road_dir_name
    if export_road_csv:
        road_output_dir.mkdir(parents=True, exist_ok=True)
        for location, subset in frame.groupby("location"):
            subset.to_csv(road_output_dir / location_to_filename(location), index=False)
            written_roads += 1

    return {
        "master_path": str(master_path),
        "road_output_dir": str(road_output_dir),
        "written_roads": written_roads,
        "rows": int(len(frame)),
        "roads": int(frame["location"].nunique()),
    }


def import_workbook_to_data(
    source_path: str | Path,
    data_dir: str | Path = "data",
    export_road_csv: bool = False,
    road_dir_name: str = "imported_roads",
) -> dict[str, object]:
    frame = extract_workbook_dataframe(source_path)
    result = export_import_results(
        frame,
        data_dir=data_dir,
        export_road_csv=export_road_csv,
        road_dir_name=road_dir_name,
    )
    result["source_path"] = str(source_path)
    return result


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Import traffic counting workbook into master dataset CSV.")
    parser.add_argument("--source", required=True, help="Path ke workbook Excel sumber.")
    parser.add_argument("--data-dir", default="data", help="Folder output data.")
    parser.add_argument(
        "--export-road-csv",
        action="store_true",
        help="Ekspor juga CSV per ruas ke subfolder imported_roads/.",
    )
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    result = import_workbook_to_data(
        source_path=args.source,
        data_dir=args.data_dir,
        export_road_csv=args.export_road_csv,
    )
    print(f"Source workbook : {result['source_path']}")
    print(f"Master dataset  : {result['master_path']}")
    print(f"Rows imported   : {result['rows']}")
    print(f"Roads imported  : {result['roads']}")
    if args.export_road_csv:
        print(f"Road CSV folder : {result['road_output_dir']}")
        print(f"Road CSV count  : {result['written_roads']}")


if __name__ == "__main__":
    main()
