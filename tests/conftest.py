import gc
import pytest

@pytest.fixture(autouse=True)
def release_destroyed_tk_widgets():
    # Destroyed Tk widgets retain callback cycles; collect outside the next Tcl initialization.
    yield
    gc.collect()
