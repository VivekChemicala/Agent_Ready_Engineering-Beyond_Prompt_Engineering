"""Synthetic medallion transaction pipeline.

Layers: ingestion -> transformation + quarantine -> consumption.
All datasets and identifiers used by this package are synthetic.
"""

from medallion_pipeline.local_runner import run_local_pipeline

__version__ = "0.1.0"
__all__ = ["run_local_pipeline", "__version__"]
