---
name: qgispluginsupport
description: Develop and test the QGIS Plugin Support (QPS) library in this repository. Use for PyQGIS and Qt changes, spectral libraries, processing algorithms, plotting, or diagnosing headless QPS test failures.
---

# QGIS Plugin Support

## Find the relevant code

- QPS can be embedded under another plugin's package name. Use relative imports within `qps/` and import Qt through `qgis.PyQt` so bindings match the host.
- For spectral libraries, follow the split in `qps/speclib/` between `core/` for data and profiles, `gui/` for widgets and plotting, `io/` for formats, and `processing/` for algorithms. Look for corresponding tests in `tests/speclib/`.
- For API compatibility, check the QGIS matrix in `.github/workflows/python-tests.yml`. If a sibling QGIS checkout exists, consult `../QGIS/src/` for ownership and signal behavior. Verify Python binding availability in the target interpreter.

## Resolve the test environment

Run from the repository root. Use the project's configured interpreter. In PyCharm, read `project-jdk-name` from `.idea/misc.xml`. It can be a symbolic SDK name. Resolve it through the IDE or match it against `conda env list` and activate the corresponding environment. Check the actual executable and dependencies before diagnosing import errors.

```bash
export QT_QPA_PLATFORM=offscreen CI=True QGIS_CONTINUOUS_INTEGRATION_RUN=true
export PYQTGRAPH_QT_LIB=PyQt6
PYTHON_BIN="$(python -c 'import sys; print(sys.executable)')"
"$PYTHON_BIN" -c 'import sys; from qgis.core import Qgis; import pyqtgraph, pytest; print(sys.executable, Qgis.QGIS_VERSION, pyqtgraph.__version__)'
```

For a fresh checkout or stale Qt resources, run `"$PYTHON_BIN" runfirst.py`. It may download missing QGIS resources. Edit resource inputs and regenerate `qps/qpsresources_rc.py` through this script.

## Run tests

Keep the environment above for direct pytest runs. Start with the affected node or module, then expand to related tests. For example, to check a GUI warning:

```bash
"$PYTHON_BIN" -m pytest --no-cov -W error::UserWarning \
  tests/speclib/test_speclib_gui.py::TestSpeclibWidgets::test_SpectralLibraryWidgetCanvas
```

`tox.ini` enables coverage and stops on the first failure. For the standard Linux run use `PYTHON_EXECUTABLE="$PYTHON_BIN" bash runtests.sh` when clearing `test-outputs/` and `test-reports/` is appropriate. The wrapper deletes both directories before running pytest.

## Write isolated regressions

- Follow nearby tests using `qps.testing.start_app()` and `TestCase`. Call `qps.initAll()` when the test depends on registered QPS components. Use `TestObjects.createSpectralLibrary()` for small in-memory fixtures.
- Prefer a local `QgsProject()` and pass it to the component under test. Register cleanup with `self.addCleanup(project.removeAllMapLayers)` when the project owns test layers.
- For Qt lifetime bugs, exercise both destruction orders and explicit disconnection. A Python wrapper can outlive its C++ object. A lambda capturing a model can keep it alive. Prefer a bound Qt slot when the receiver should control the connection lifetime.
- Distinguish pyqtgraph `SignalProxy.disconnect()` from `QObject.disconnect(connection)` for a `QMetaObject.Connection`. Check console output for callback tracebacks even when pytest reports success. Rerun affected tests together if the failure depends on garbage collection or test order.
