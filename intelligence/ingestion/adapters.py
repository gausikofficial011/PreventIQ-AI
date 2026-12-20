"""Dataset adapters for external research sources (LBNL HVAC FDD, BDG2).

Maintains strict provenance tracking so research baselines, energy meters,
and synthetic demo data are never conflated.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import pandas as pd

from intelligence.ingestion.parser import apply_mapping_and_normalize, suggest_column_mapping


class DatasetAdapter(ABC):
    name: str
    source_url: str
    license_note: str
    has_verified_fault_labels: bool

    @abstractmethod
    def adapt(self, df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
        """Normalize source dataframe to PREVENTIQ canonical schema."""


class LBNLAdapter(DatasetAdapter):
    """Adapter for Lawrence Berkeley National Laboratory HVAC FDD CSV releases."""

    name = "LBNL HVAC FDD"
    source_url = "https://faultdetection.lbl.gov/"
    license_note = "Check release-specific open research / BSD terms on LBNL portal."
    has_verified_fault_labels = True

    _LBNL_MAP = {
        "Datetime": "timestamp",
        # Legacy / descriptive LBNL headers
        "AHU: Supply Air Temperature": "supply_air_temperature",
        "AHU: Return Air Temperature": "return_air_temperature",
        "AHU: Outdoor Air Temperature": "outdoor_air_temperature",
        "AHU: Supply Air Volumetric Flow Rate": "airflow",
        "AHU: Supply Air Fan Power": "fan_power",
        "AHU: Cooling Coil Valve Control Signal": "valve_command",
        "AHU: Cooling Coil Valve Position": "valve_response",
        "AHU: Supply Air Duct Static Pressure": "pressure_differential",
        # Verified real LBNL Simulated SD-AHU CSV headers (units: °F, CFM, W, ratio 0-1, inWG)
        "SA_TEMP": "supply_air_temperature",
        "RA_TEMP": "return_air_temperature",
        "OA_TEMP": "outdoor_air_temperature",
        "SA_CFM": "airflow",
        "SF_WAT": "fan_power",
        "CHWC_VLV_DM": "valve_command",
        "CHWC_VLV": "valve_response",
        "SA_SP": "pressure_differential",
    }

    _LBNL_UNIT_OVERRIDES = {
        "SA_TEMP": "°F",
        "RA_TEMP": "°F",
        "OA_TEMP": "°F",
        "SF_WAT": "W",
        "CHWC_VLV_DM": "ratio",
        "CHWC_VLV": "ratio",
        "SA_SP": "inWG",
    }

    def adapt(self, df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
        mapping = {c: self._LBNL_MAP[c] for c in df.columns if c in self._LBNL_MAP}
        auto = suggest_column_mapping(list(df.columns))
        for k, v in auto.items():
            mapping.setdefault(k, v)
        unit_ov = {c: self._LBNL_UNIT_OVERRIDES[c] for c in df.columns if c in self._LBNL_UNIT_OVERRIDES}
        normalized, extra = apply_mapping_and_normalize(df, mapping, unit_overrides=unit_ov)
        meta = {
            "adapter": self.name,
            "source_url": self.source_url,
            "license_note": self.license_note,
            "has_verified_fault_labels": self.has_verified_fault_labels,
            "mapped_columns": mapping,
            "extra_columns": extra,
        }
        return normalized, meta


class BDG2Adapter(DatasetAdapter):
    """Adapter for Building Data Genome Project 2 hourly energy baselines.

    NOTE: BDG2 is NOT a labeled HVAC fault-diagnosis dataset.
    Use strictly for energy consumption baselining and anomaly stress testing.
    """

    name = "Building Data Genome Project 2"
    source_url = "https://github.com/buds-lab/building-data-genome-project-2"
    license_note = "MIT License"
    has_verified_fault_labels = False

    def adapt(self, df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
        mapping = suggest_column_mapping(list(df.columns))
        normalized, extra = apply_mapping_and_normalize(df, mapping)
        meta = {
            "adapter": self.name,
            "source_url": self.source_url,
            "license_note": self.license_note,
            "has_verified_fault_labels": False,
            "warning": "BDG2 contains building-level meters, NOT confirmed equipment fault labels.",
            "mapped_columns": mapping,
            "extra_columns": extra,
        }
        return normalized, meta


ADAPTER_REGISTRY: dict[str, DatasetAdapter] = {
    "lbnl_fdd": LBNLAdapter(),
    "bdg2": BDG2Adapter(),
}
