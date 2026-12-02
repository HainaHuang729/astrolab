"""Create small synthetic FITS files for the photometry and WBPP guide."""
import argparse
from pathlib import Path

import numpy as np
from astropy.io import fits


def write_inputs(output: Path) -> None:
    """Write equal-flux comparison stars, a light frame and two dark calibration files."""
    output.mkdir(parents=True, exist_ok=True)
    y, x = np.indices((96, 96))
    frame = np.full((96, 96), 0.01, dtype=np.float32)
    for cx in (20, 70):
        frame += 0.3 * np.exp(-((x - cx) ** 2 + (y - 45) ** 2) / 4.5)
    for index in range(2):
        header = fits.Header({"MJD-AVG": 61000 + index * 0.001, "FILTER": "V"})
        fits.writeto(output / f"stars{index}.fits", frame, header)
    for name, size, value in (("light", 32, 0.5), ("dark", 32, 0.125), ("other-dark", 16, 0.125)):
        fits.writeto(output / f"{name}.fits", np.full((size, size), value, dtype=np.float32))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory for new example files")
    write_inputs(parser.parse_args().output)
