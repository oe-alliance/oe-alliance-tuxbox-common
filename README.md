oe-alliance-tuxbox-common
=========================

Tuxbox common files (list of known transponders).

T2MI overrides
--------------

Some T2MI PIDs are only listed on the LyngSat pages of the single transponders, not on
the satellite pages that `satellites.xml` is generated from. They are kept in
`overrides/satellites-t2mi.xml` (one line per T2MI stream: position, frequency,
polarization, PLP id and PID).

After updating `src/satellites.xml`, run:

    python3 tools/apply_t2mi_overrides.py

This only edits the transponder lines that need a `t2mi_pid` (or adds a copy for an
extra PLP/PID); the rest of the file stays unchanged. Running it again changes nothing.
`--check` only reports whether `satellites.xml` is up to date (used by the GitHub Action).
