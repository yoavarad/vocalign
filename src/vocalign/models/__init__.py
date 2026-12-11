"""The resident local language model: settings and the LocalModel seam.

Only vocalign.models.llama_cpp_adapter imports llama-cpp-python.
"""

from vocalign.models.local_model import GeneratedText, LocalModel
from vocalign.models.settings import ModelSettings, Sampling

__all__ = ["GeneratedText", "LocalModel", "ModelSettings", "Sampling"]
