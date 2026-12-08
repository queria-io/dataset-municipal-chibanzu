"""自治体の地番図を取得し、Queria 用のテーブルをビルドする。"""

import argparse
import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from dbt.cli.main import dbtRunner

from pipelines.parcel import write_staging


def main() -> None:
    """手元の DuckDB、または FDL の作業カタログをビルドする。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        choices=("local", "fdl"),
        default="fdl" if os.getenv("FDL_WORKING") else "local",
    )
    parser.add_argument(
        "--select",
        help="build only these dbt models (e.g. parcel_match) on the tables already in the catalog, "
        "without fetching the sources again",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s", force=True)

    if args.target == "local":
        Path("data").mkdir(exist_ok=True)

    with TemporaryDirectory(prefix="municipal-chibanzu-") as directory:
        if not args.select:
            write_staging(Path(directory))
        os.environ["MUNICIPAL_CHIBANZU_STAGE"] = directory
        dbt = dbtRunner()
        build = ["build", "--select", args.select] if args.select else ["build"]
        for command in (build, ["docs", "generate"]):
            result = dbt.invoke([*command, "--target", args.target])
            if not result.success:
                raise SystemExit(f"dbt {' '.join(command)} failed")


if __name__ == "__main__":
    main()
