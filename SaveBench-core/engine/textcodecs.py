# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The text codecs Save Garage and the standard library look up by name, loaded once while the program starts.

1.69.0 (GitHub #767, Discord uppereastsides; an Apple silicon Mac, Python 3.9.6, desktop app and browser version alike): a
download ended with LookupError('unknown encoding: ascii') although the same Python knew ascii when it was tried on its
own. Python loads a codec from a file the first time a program names it, and the encodings package remembers a load
that failed for as long as the program runs, so one bad moment (two threads loading it at once, a file that couldn't be
read just then) leaves that codec unknown until a restart. Why it happens on that Mac isn't known. So the codecs are
loaded here, before any other thread runs, and one the encodings package has given up on is loaded again."""
import codecs
import importlib

# ascii and latin-1: file text and HTTP; cp437: every name in a zip file; idna: host names; the rest: save and web text
NAMES = {'ascii': 'ascii', 'latin_1': 'latin_1', 'cp437': 'cp437', 'idna': 'idna', 'utf_8': 'utf_8', 'utf_8_sig': 'utf_8_sig',
         'utf_16_le': 'utf_16_le'}


def _again(name):
    """A codec search function, asked only after the encodings package answered that it doesn't know the name."""
    module = NAMES.get(name.lower().replace('-', '_').replace(' ', '_'))
    if module is None:
        return None
    try:
        importlib.invalidate_caches()
        return importlib.import_module('encodings.' + module).getregentry()
    except Exception as exc:                    # said, so a report shows the reason the lookup error hides
        print('Python could not load its %s codec: %r' % (module, exc), flush=True)
        return None


def load():
    """Load every codec of NAMES; the names of those that can't be."""
    missing = []
    for name in NAMES:
        try:
            codecs.lookup(name)
        except LookupError:
            missing.append(name)
    return missing


codecs.register(_again)
MISSING = load()
