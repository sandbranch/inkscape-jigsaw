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
> Added, ported from Mario Voigt's copy in MightyScape (FabLab Chemnitz):
> * "Create separated pieces": one closed path per piece. Each piece is a
>   row strip intersected with a column strip by Inkscape's
>   Path > Intersection, run in the background through `inkex.command`.
>   Without a runnable Inkscape it falls back to the old strips for manual
>   booleans. "Spread pieces apart" moves the pieces away from the centre
>   by a percentage of a piece.
> * Width/Height can be the size of one piece instead of the whole box.
> * Colours for the border and pieces and for the jigsaw lines (both
>   Ponoko cut blue by default).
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

The "Create separated pieces" checkbox does the boolean cuts by running Inkscape in the background.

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
