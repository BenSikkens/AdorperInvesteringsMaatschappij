"""The names the app shows to its user.

The app is called after the investor's own company. "AI-mij" is the short name: "mij" is
short for "maatschappij" (company), and the app was written with the help of AI.

Only visible names live here. The Python package stays ``aexapp`` and the data folder stays
``AexApp`` (:data:`aexapp.paths.APP_DIR_NAME`), so history and settings are not lost.
"""

#: Full name of the app.
APP_NAME = "Adorper Investerings Maatschappij"

#: Short name, used where there is little room (shortcut, program file, message boxes).
SHORT_NAME = "AI-mij"

#: Title of the main window: both names.
WINDOW_TITLE = f"{SHORT_NAME} - {APP_NAME}"
