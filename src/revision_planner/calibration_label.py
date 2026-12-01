"""Calibration provenance for grade-model forecasts."""

from enum import StrEnum


class CalibrationLabel(StrEnum):
    SYNTHETIC = "synthetic_calibration"
    EXTERNAL = "external_corpus_calibration"
    PERSONALIZED = "personalized_calibration"
    FALLBACK = "fallback"
