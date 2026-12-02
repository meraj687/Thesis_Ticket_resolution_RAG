"""
SAP MDG Intelligent Support Assistant.

Importing this package configures the machine-learning runtime BEFORE
transformers / sentence-transformers are loaded anywhere else in the process.

Why this is here
----------------
`transformers` probes for TensorFlow at import time whenever it can find it.
On a machine where TensorFlow is installed but its protobuf runtime does not
match (a very common state when several projects share one global Python), the
probe fails with:

    google.protobuf.runtime_version.VersionError:
    Detected incompatible Protobuf Gencode/Runtime versions ...

...even though this project only ever uses PyTorch. Setting USE_TORCH=1 and
USE_TF=0 makes transformers substitute lightweight dummy objects for the
TensorFlow classes and skip the import entirely.

Both values use setdefault, so anything you export in your own shell still
wins.
"""

import os

# Use PyTorch; never import TensorFlow (see docstring above).
os.environ.setdefault("USE_TORCH", "1")
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("USE_JAX", "0")

# Quieter, more deterministic startup.
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

__version__ = "1.1.0"
