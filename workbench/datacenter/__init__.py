"""Google Drive data center for the Signal Lab workbench.

Real-time analysis reads the local SQLite store. Google Drive is the archive,
not the live quote path.
"""

from workbench.datacenter.runtime import start_background

__all__ = ["start_background"]
