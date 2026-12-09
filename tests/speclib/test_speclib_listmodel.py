import unittest

from qgis.PyQt.QtTest import QAbstractItemModelTester
from qgis.PyQt.QtWidgets import QListView
from qgis.core import QgsProject, QgsVectorLayer, edit

from qps.speclib.core import is_spectral_library
from qps.speclib.core.spectrallibrary import SpectralLibraryUtils
from qps.speclib.gui.spectrallibrarylistmodel import SpectralLibraryListModel
from qps.testing import TestCase, TestObjects, start_app

start_app()


class SpectralLibraryListModelTests(TestCase):
    def test_speclib_list_model(self):
        model = SpectralLibraryListModel()
        model.setShowAll(False)
        self.assertEqual(model.project(), QgsProject.instance())

        sl1 = TestObjects.createSpectralLibrary(name='SL1')
        sl2 = TestObjects.createSpectralLibrary(name='SL2')
        rl1 = TestObjects.createRasterLayer(name='RL1')
        vl1 = TestObjects.createVectorLayer(name='VL1')

        p = QgsProject()

        model.setProject(p)
        self.assertEqual(p, model.project())
        self.assertEqual(0, model.rowCount())

        p.addMapLayer(sl1)
        self.assertEqual(1, model.rowCount())

        p.addMapLayer(sl2)
        self.assertEqual(2, model.rowCount())
        p.addMapLayers([rl1, vl1])
        self.assertEqual(2, model.rowCount())

        p.takeMapLayer(sl1)
        self.assertEqual(1, model.rowCount())

        self.assertEqual([sl2], model.spectralLibraries())

        p.addMapLayer(sl1)

        _ = QAbstractItemModelTester(model, QAbstractItemModelTester.FailureReportingMode.Fatal)
        view = QListView()
        view.setModel(model)

        self.showGui(view)

    def test_vector_layer_becomes_spectral_library(self):
        """Test that a vector layer is listed after it gets a spectral profile field."""
        model = SpectralLibraryListModel()
        p = QgsProject()
        model.setProject(p)

        # Create a regular vector layer (not a spectral library)
        vl = TestObjects.createVectorLayer(name='VL1')
        self.assertIsInstance(vl, QgsVectorLayer)
        self.assertFalse(is_spectral_library(vl))
        self.assertEqual(0, model.rowCount())

        # Add the vector layer to the project
        p.addMapLayer(vl)
        # The vector layer should NOT be listed yet (no spectral profile field)
        self.assertEqual(0, model.rowCount())

        # Add a spectral profile field to the vector layer
        with edit(vl):
            SpectralLibraryUtils.addSpectralProfileField(vl, 'profile')
        self.assertTrue(is_spectral_library(vl))

        # Now the vector layer should be listed as a spectral library
        model.invalidateFilter()  # refreshed the model, because a change of the vector layer editWidget
        # is not noted by the model
        self.assertEqual(1, model.rowCount())
        self.assertIn(vl, model.spectralLibraries())


if __name__ == '__main__':
    unittest.main()
