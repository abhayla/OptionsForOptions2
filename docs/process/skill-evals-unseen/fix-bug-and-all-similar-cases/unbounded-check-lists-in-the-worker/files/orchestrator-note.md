# Note from reading the merged diff (GC-MU step 4, round 3)

The worker class in backend/ofo_app/background.py keeps `checks` (strategy id and time of every check run) and `errors` (strategy id and error name) as lists on the instance. Nothing removes entries. The lists exist so tests and the status page can look at recent activity.
