"""AI-mij, the stock data app of the Adorper Investerings Maatschappij.

A personal desktop app that stores and charts daily data for the AEX index
and its constituent stocks. The code is split into three layers:

- ``aexapp.datasource``: market data providers behind a common interface.
- ``aexapp.repository``: storage; all database access goes through it.
- ``aexapp.ui``: the PySide6 desktop interface.
"""

__version__ = "0.1.0"
