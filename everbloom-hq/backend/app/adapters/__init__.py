"""Everbloom HQ agent adapters.

Each adapter wraps a locally installed agent CLI using only its documented
interface. No unrestricted shell execution; adapters run a fixed command
with a fixed set of flags and parse structured output.
"""
from .base import BaseAdapter
from .pi_adapter import PiAdapter
from .omp_adapter import OMPAdapter
from .hermes_adapter import HermesAdapter

__all__ = ["BaseAdapter", "PiAdapter", "OMPAdapter", "HermesAdapter"]

ADAPTER_CLASSES = {
    "pi": PiAdapter,
    "omp": OMPAdapter,
    "hermes": HermesAdapter,
}


def get_adapter(adapter_name):
    cls = ADAPTER_CLASSES.get(adapter_name)
    if cls is None:
        raise ValueError(f"Unknown adapter: {adapter_name}")
    return cls()
