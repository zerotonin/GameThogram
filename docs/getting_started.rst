Getting started
===============

Download
--------

Ready-made programs for Windows, macOS and Linux are on the `Releases page
<https://github.com/zerotonin/GameThogram/releases/latest>`_. Unzip the
archive and start ``GameThogram``. The archives are not signed yet, so
Windows and macOS ask once whether to trust the program.

Entries in the Start menu, the Launchpad or the app menu need an installer;
installers come with version 1.0. Until then the unzipped program is
started from its folder, and its window carries the GameThogram icon in the
task bar and the dock.

Install from source
-------------------

.. code-block:: bash

   git clone https://github.com/zerotonin/GameThogram.git
   cd GameThogram
   conda env create -f environment.yml
   conda activate pyvisor
   pip install -e .
   gamethogram

On GNOME and other Wayland desktops the task bar shows the GameThogram icon
only once its desktop entry is installed. Run ``gamethogram-desktop-entry``
once: it writes the entry and the icon to your data folder
(``$XDG_DATA_HOME``, by default ``.local/share`` in your home folder) and
puts GameThogram in the app menu. ``gamethogram-desktop-entry --remove``
deletes both. The entry starts the GameThogram of the environment it was
run from, so run it again after installing in another one. Windows, macOS
and X11 show the icon without it.

First session
-------------

1. Plug in the gamepad before you start the program.
2. **Behaviours** tab: name the animals and their behaviours; pick a colour
   and an icon for each.
3. **Button assignment** tab: choose the gamepad and assign a button to
   every behaviour and to the movie controls.
4. **Analysis** tab: open the video and press **Run Scorer**. The scorer
   window plays the video; a button press switches its behaviour on, the
   next press switches it off. ``F1`` shows the bindings.
5. Close the scorer window and export the scores as text, Excel or MATLAB
   tables; the **Results overview** tab plots them.

A session is saved next to the video and restored when the same video is
opened again. Settings live in the user data folder, which the
**Troubleshooting** section of the README names for each system.
