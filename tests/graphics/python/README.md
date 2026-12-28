# Orbit Lab for Python

Use Python 3.12 and a desktop with OpenGL 3.3 support. In this directory,
activate a virtual environment and run the following commands.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python src/main.py
```

Add with Right, undo with Left and reset with R. The tally starts at zero
and stops at the limit in `assets/limit.txt`. Escape closes the window.

Click **Run all tests** or press Enter. For six seconds the app measures
frame intervals and reads back the shape and image regions from OpenGL.
It checks both regions for change, verifies the decoded planet and exercises
the tally bounds. A resize restarts the measurement. The last result stays
on screen until the next run. The terminal prints the individual checks,
setup time and renderer. Physical GPU and audio checks require separate tests.
