"""Downloads the open data (about 730 MB) into data/raw.   python -m planner.download"""
import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
HF = "https://huggingface.co/datasets/piebro/deutsche-bahn-data/resolve/main/monthly_processed_data/"
FILES = {"fv.zip": "https://download.gtfs.de/germany/fv_free/latest.zip",
         "rv.zip": "https://download.gtfs.de/germany/rv_free/latest.zip",
         "d10.parquet": HF + "data-2026-10.parquet", "d11.parquet": HF + "data-2026-11.parquet"}


def main():
    import duckdb
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        if not (RAW / name).exists():
            print("downloading", name)
            urllib.request.urlretrieve(url, RAW / (name + ".part"))
            (RAW / (name + ".part")).rename(RAW / name)
        if name.endswith(".zip"):
            zipfile.ZipFile(RAW / name).extractall(RAW / name[:2])
    con = duckdb.connect()
    con.execute(f"SET memory_limit='3GB'; SET temp_directory='{RAW / 'tmp'}'; SET preserve_insertion_order=false")
    sql = (RAW.parent.parent / "sql" / "slim_stops.sql").read_text()
    for month in ("10", "11"):
        out = RAW.parent / f"stops_2026_{month}.parquet"
        con.execute(sql.replace("{src}", str(RAW / f"d{month}.parquet")).replace("{dst}", str(out)))
        print("wrote", out.name)
    q = (RAW.parent.parent / "sql" / "buffer_before_ice.sql").read_text().replace("{src}", str(RAW.parent / "stops_2026_11.parquet"))
    con.execute(q).df().to_csv(RAW.parent.parent / "results" / "buffer_before_ice.csv", index=False)


if __name__ == "__main__":
    main()
