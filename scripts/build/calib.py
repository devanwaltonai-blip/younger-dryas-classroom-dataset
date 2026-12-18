"""Radiocarbon calibration against IntCal20, written out in full so students can read it.

A radiocarbon age is not a calendar age. Calibration asks, for every possible
calendar year, how well the measured radiocarbon age matches what the
calibration curve says that year should give. The result is a probability
for each calendar year, not a single number.
"""
import numpy as np

from common import RAW

STEP = 5                                   # years between grid points
GRID = np.arange(5000, 21001, STEP)        # calendar ages considered, cal BP


def load_intcal():
    cal, c14, sig = [], [], []
    for line in open(RAW / "CL21_intcal20" / "intcal20.14c", encoding="utf-8", errors="replace"):
        if line.startswith("#") or not line.strip():
            continue
        p = line.split(",")
        cal.append(float(p[0])); c14.append(float(p[1])); sig.append(float(p[2]))
    cal, c14, sig = np.array(cal[::-1]), np.array(c14[::-1]), np.array(sig[::-1])
    return np.interp(GRID, cal, c14), np.interp(GRID, cal, sig)


CURVE_MU, CURVE_SIG = load_intcal()


def calibrate(c14_age, c14_error):
    """Probability of each calendar year in GRID for each date. Returns an (n, len(GRID)) array whose rows sum to 1."""
    a = np.asarray(c14_age, dtype="float64")[:, None]
    e = np.asarray(c14_error, dtype="float64")[:, None]
    var = e ** 2 + CURVE_SIG[None, :] ** 2
    pdf = np.exp(-0.5 * (a - CURVE_MU[None, :]) ** 2 / var) / np.sqrt(var)
    total = pdf.sum(axis=1, keepdims=True)
    total[total == 0] = 1.0
    return pdf / total


def summarise(pdf):
    """Median and 95% range (older limit, younger limit) in cal BP for each row of pdf."""
    c = np.cumsum(pdf, axis=1)
    def at(q):
        idx = np.clip((c >= q).argmax(axis=1), 0, len(GRID) - 1)
        return GRID[idx]
    return at(0.5), at(0.975), at(0.025)


def uncalibrate(cal_ages, rng, lab_error=50):
    """Radiocarbon ages that true calendar ages would produce, with measurement noise."""
    mu = np.interp(cal_ages, GRID, CURVE_MU)
    sig = np.interp(cal_ages, GRID, CURVE_SIG)
    return mu + rng.normal(0, np.sqrt(sig ** 2 + lab_error ** 2))
