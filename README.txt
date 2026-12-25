Pink Bouquet — Interactive 3D Generative Gift Animation
=======================================================

3-Step Setup & Run (Windows & Mac)
----------------------------------

1. Install Python 3 (if you don't have it yet) from https://www.python.org/downloads/
   (On Windows, check "Add Python to PATH" during installation.)

2. Open Terminal (Mac) or Command Prompt (Windows) and install the two required packages:

       pip install numpy pillow

   (On Mac, if `pip` isn't found, run: `pip3 install numpy pillow`)

3. Run the animation:

       python pink_bouquet_clean.py

   (On Mac, if `python` isn't found, run: `python3 pink_bouquet_clean.py`)

   Controls while running:
   - Click anywhere or press `R` to replay from the start
   - Press `Esc` to close the window
   - Optional: run `python pink_bouquet_clean.py --export` (requires FFmpeg) to save a 1080x1920 `output.mp4`


How to Customize Your Gift
--------------------------
Open `pink_bouquet_clean.py` in any text editor (Notepad, TextEdit, VS Code) and edit the 4 variables at the very top:

- `RECIPIENT_NAME = "for you"`                        -> text on the hanging gift tag (lowercase looks softest)
- `OPENING_TEXT   = "Real flowers die. These don't."` -> top line shown after zoom-out (set `""` to hide)
- `CLOSING_TEXT   = "Yours, forever."`                -> closing line typed beneath the bow (set `""` to hide)
- `ACCENT_THEME   = "pink"`                           -> color theme: `"pink"`, `"red"`, or `"white"`

Save the file and run Step 3 again!
