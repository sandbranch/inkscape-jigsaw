> **Branch `inkscape-1.4` (sandbranch fork).** Tested with Inkscape 1.4.3.
> This branch fixes:
> * Documents with a scaled viewBox (user unit not 1 mm or 1 px): the
>   jigsaw came out the wrong size and far off the page (upstream issue #22).
> * Corner radius, border width and border radius now use the chosen
>   Units like width and height; before they were raw user units, so in a
>   px document "5" with Units mm gave a 5 px radius.
> * A jigsaw added to a transformed layer is no longer moved and scaled.
> * The experimental "Create pieces" option made broken column strips
>   (rotated and unrotated coordinates mixed); they are now proper closed
>   strips like the rows.
> * Cut lines are 0.1 mm wide in every document.
> * The .inx uses `<label>` and `<option>` instead of the old
>   `type="description"` and `<item>`.
>
> Install by copying `Lasercut_jigsaw.inx` and `Lasercut_jigsaw.py` (note the
> underscore) into `~/.config/inkscape/extensions`. Tests: `pytest tests`
> with inkex 1.4 importable. All credit for the extension goes to Mark
> Schafer (Neon22).

Inkscape-jigsaw
===============

![Default generated jigsaw](default-jigsaw.svg)

An extension for Inkscape that creates jigsaw shaped pieces. Options for back, and single cut pieces.
Creates a jigsaw puzzle for laser cutting.
* set dimensions in various units,
* number of pieces in X,Y,
* randomness and size of tabs,
* rounded corners, and a backing as an option.
* packed neatly for minimal cutting.
* uses minimal lines to optimise for laser cutting (e.g. when using packed backboard).

May one day be extended to do boolean cuts and create separate pieces. (Will require DBUS  or some other way to call boolean ops from a plugin.)

Currently there is an experimental checkbox which will create pieces suitable for laborious manual boolean operations.

Useful if you want separate jigsaw pieces.

Install
-------

Download from Inkscape's Extensions page [here](https://inkscape.org/~Neon22/%E2%98%85lasercut-jigsaw).

### Linux
Copy extension files `Lasercut-jigsaw.inx` and `Lasercut-jigsaw.py` into `~/.config/inkscape/extensions`.

### Windows
Copy extension files `Lasercut-jigsaw.inx` and `Lasercut-jigsaw.py` into the path shown in Inkscape preferences.
See Edit > Preferences > System: User extensions.


Usage
-----

Go to the Extensions menu > Render > Lasercut Jigsaw...
