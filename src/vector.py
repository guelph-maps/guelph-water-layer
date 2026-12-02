"""Build vector (MVT) tiles by driving tippecanoe inside WSL.

tippecanoe does not run natively on Windows, so this module shells out to
`wsl.exe`. See wsl-setup.md for the one-time WSL + tippecanoe install.

Only the big files cross the WSL boundary: tippecanoe runs on WSL's own disk
(layerkit.wsl.tippecanoe) and the one .mbtiles is exploded into the
``{z}/{x}/{y}.pbf`` tree on the Windows side (layerkit.mbtiles.explode).
Writing SQLite over the 9P share and copying every small tile across it with
``cp -r`` were what made this step slow.
"""

import os
import time

from layerkit import mbtiles, wsl

from src import config


def build_vector():
    """Run tippecanoe and explode it into build/site/tiles/vector/{z}/{x}/{y}.pbf.

    Two layers in one tileset: ``basins`` and ``watercourses``, so an iD user
    can switch the creek corridors off. Returns the number of .pbf files.
    """
    for path in (config.BASINS_SLIM_PATH, config.CREEKS_SLIM_PATH):
        if not os.path.isfile(path):
            raise RuntimeError(f"Slim GeoJSONL not found: {path}. Run 'slim' first.")
    os.makedirs(config.BUILD_DIR, exist_ok=True)

    options = (
        f"-Z{config.VECTOR_MINZOOM} -z{config.VECTOR_MAXZOOM} "
        f"--no-tile-size-limit --no-feature-limit "
        f"-n 'Guelph Stormwater Basins and Watercourses' "
        f"-A '{config.ATTRIBUTION}' --force"
    )
    print("Running tippecanoe ...")
    started = time.perf_counter()
    inputs = [(config.VECTOR_BASINS_LAYER, config.BASINS_SLIM_PATH),
              (config.VECTOR_CREEKS_LAYER, config.CREEKS_SLIM_PATH)]
    stderr = wsl.tippecanoe(options, inputs, config.MBTILES_PATH,
                            config.WSL_DISTRO, "guelph-water")
    print(f"tippecanoe: {time.perf_counter() - started:.1f}s")
    dropped = [ln for ln in stderr.splitlines() if "dropping" in ln.lower()]
    if dropped:
        print("WARNING: tippecanoe reported dropped features:")
        for line in dropped:
            print(f"  {line}")

    print("Exploding mbtiles to a pbf directory ...")
    started = time.perf_counter()
    pbf_count, stale = mbtiles.explode(config.MBTILES_PATH, config.VECTOR_TILE_DIR)
    print(f"Vector tiles: {pbf_count:,} .pbf files in {config.VECTOR_TILE_DIR} "
          f"({time.perf_counter() - started:.1f}s)")
    if stale:
        print(f"Vector tiles: removed {stale:,} stale tiles an earlier build left behind")
    if pbf_count == 0:
        raise RuntimeError("tippecanoe produced no vector tiles.")
    return pbf_count
