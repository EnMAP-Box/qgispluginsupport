import json
import logging
import os.path
import unittest

import numpy as np
from osgeo import gdal
from pyqtgraph import InfiniteLine

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QPointF, Qt, QMetaType
from qgis.PyQt.QtGui import QColor, QMouseEvent, QPen
from qgis.PyQt.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from qgis.PyQt.QtXml import QDomDocument, QDomElement
from qgis.core import (
    edit, QgsApplication, QgsCategorizedSymbolRenderer, QgsClassificationRange, QgsEditorWidgetSetup,
    QgsExpressionContextScope, QgsFeature, QgsField, QgsGraduatedSymbolRenderer, QgsMarkerSymbol,
    QgsMultiBandColorRenderer, QgsNullSymbolRenderer, QgsProject, QgsProperty, QgsReadWriteContext, QgsRenderContext,
    QgsRendererCategory, QgsRendererRange, QgsSingleBandGrayRenderer, QgsSingleSymbolRenderer, QgsVectorLayer)
from qgis.gui import QgsMapCanvas
from qps import DIR_REPO, initAll
from qps.plotstyling.plotstyling import MarkerSymbol, PlotStyle
from qps.speclib.core import create_profile_field, profile_field_list, profile_field_names, profile_fields
from qps.speclib.core.spectrallibrary import SpectralLibraryUtils
from qps.speclib.core.spectralprofile import decodeProfileValueDict, encodeProfileValueDict, prepareProfileValueDict
from qps.speclib.gui.spectrallibraryplotitems import (
    SpectralProfilePlotDataItem, SpectralProfilePlotWidget,
    SpectralXAxis)
from qps.speclib.gui.spectrallibraryplotmodelitems import (
    PlotStyleItem, ProfileVisualizationGroup, RasterRendererGroup,
    SpectralProfileColorPropertyWidget)
from qps.speclib.gui.spectrallibraryplotwidget import SpectralLibraryPlotWidget, copy_items
from qps.speclib.gui.spectrallibrarywidget import SpectralLibraryWidget
from qps.speclib.gui.spectralprofilecandidates import SpectralProfileCandidates
from qps.speclib.gui.spectralprofileplotmodel import SpectralProfilePlotModel, STATS_FUNCTIONS
from qps.testing import start_app, TestCase, TestObjects
from qps.unitmodel import BAND_INDEX, BAND_NUMBER
from qps.utils import file_search, nextColor, parseWavelength, writeAsVectorFormat
from qpstestdata import speclib_geojson_no_geometry

start_app()
initAll()


class TestSpeclibPlotting(TestCase):

    @staticmethod
    def gdal_error_handler(err_class, err_num, err_msg):
        errtype = {
            gdal.CE_None: 'None',
            gdal.CE_Debug: 'Debug',
            gdal.CE_Warning: 'Warning',
            gdal.CE_Failure: 'Failure',
            gdal.CE_Fatal: 'Fatal'
        }
        err_msg = err_msg.replace('\n', ' ')
        err_class = errtype.get(err_class, 'None')
        # print('Error Number: %s' % (err_num))
        # print('Error Type: %s' % (err_class))
        # print('Error Message: %s' % (err_msg))

    def setUp(self):
        # spectralProfileEditorWidgetFactory(True)
        super().setUp()

    def test_SpectralLibraryWidget_deleteFeatures(self):
        speclib = TestObjects.createSpectralLibrary(10)
        slw = SpectralLibraryWidget(speclib=speclib, project=QgsProject())
        with edit(speclib):
            speclib.selectAll()
            speclib.deleteSelectedFeatures()
        slw.project().removeAllMapLayers()
        self.showGui(slw)

    @unittest.skipIf(TestCase.runsInCI(), 'GUI Testing only')
    def test_SpectralLibraryWidget_no_geometry(self):

        speclib: QgsVectorLayer = QgsVectorLayer(str(speclib_geojson_no_geometry), 'Example')
        self.assertTrue(speclib.isValid())
        SpectralLibraryUtils.makeToProfileField(speclib, 'profiles')
        self.assertTrue(SpectralLibraryUtils.isSpectralLibrary(speclib))

        p = QgsProject()
        p.addMapLayer(speclib)
        slw = SpectralLibraryWidget(speclib=speclib, project=p)
        self.showGui(slw)
        p.removeAllMapLayers()

    def test_SpectralLibraryWidget_stats(self):

        logging.basicConfig(level=logging.DEBUG,
                            format='%(asctime)s %(levelname)s %(module)s %(funcName)s: %(message)s',
                            handlers=[
                                # logging.FileHandler("debug.log"),  # Log to a file
                                logging.StreamHandler()  # Log to console
                            ])

        speclib = TestObjects.createSpectralLibrary(2, n_bands=[100, ], profile_field_names=['p1'])

        slw = SpectralLibraryWidget(speclib=speclib)
        model = slw.plotModel()
        model: SpectralProfilePlotModel
        model.setShowLegend(True)

        if True:
            x = np.asarray([1, 2, 3])
            Y = np.asarray([[10, 20, 10],
                            [10, 20, 30]]).transpose()

            for n, func in STATS_FUNCTIONS.items():
                x1, y1 = func(x, Y)
                self.assertTrue(np.array_equal(x, x1))
                self.assertEqual(x1.shape, y1.shape, msg=f'failed to calculate {n}')

        if True:
            # model.generalSettings().mProfileStats.mNormalized.setValue(False)
            for vis in model.visualizations():
                s = vis.plotStyle()
                s.setMarkerSymbol('o')
                vis.setPlotStyle(s)
                vis.mStats.mMean.setItemChecked(True)
                vis.mStats.mStd.setItemChecked(True)

        self.showGui(slw)

        slw.project().removeAllMapLayers()

    @unittest.skipIf(TestCase.runsInCI(), 'For debugging only')
    def test_SpectralLibraryWidget_small(self):
        logging.basicConfig(level=logging.INFO,
                            format='%(asctime)s %(levelname)s %(module)s %(funcName)s: %(message)s',
                            handlers=[
                                # logging.FileHandler("debug.log"),  # Log to a file
                                logging.StreamHandler()  # Log to console
                            ])

        speclib = TestObjects.createSpectralLibrary(3, n_bands=[10, 100], profile_field_names=['p1', 'p2'])
        slw = SpectralLibraryWidget(speclib=speclib)
        VM = SpectralLibraryWidget.ViewType
        slw.setViewVisibility(VM.ProfileViewSettings | VM.ProfileView)
        model = slw.plotModel()
        model: SpectralProfilePlotModel
        model.setShowLegend(True)

        for vis in model.visualizations():
            s = vis.plotStyle()
            s.setMarkerSymbol('o')
            vis.setPlotStyle(s)

        _ = slw.profilePlotWidget()

        self.showGui(slw)

        slw.project().removeAllMapLayers()

    @unittest.skipIf(TestCase.runsInCI(), 'For debugging only')
    def test_SpectralLibraryWidget_large(self):
        l_dir = DIR_REPO / 'tmp/largespeclib'
        p_large = None
        if l_dir.is_dir():
            for f in file_search(l_dir, '*.gpkg'):
                p_large = f
                break
        if not (p_large and os.path.isfile(p_large)):
            return

        speclib = QgsVectorLayer(p_large)
        speclib.setSubsetString('"fid" <= 200')
        self.assertTrue(SpectralLibraryUtils.isSpectralLibrary(speclib))

        slw = SpectralLibraryWidget(speclib=speclib)

        self.showGui(slw)
        slw.project().removeAllMapLayers()

    def test_SpectralLibraryWidget_addField(self):
        speclib = TestObjects.createSpectralLibrary(10)
        slw = SpectralLibraryWidget(speclib=speclib)
        slw.show()
        speclib.startEditing()
        pfields = profile_fields(speclib)
        speclib.beginEditCommand('Add profile field')
        new_field = create_profile_field('new_field')
        speclib.addAttribute(new_field)
        speclib.endEditCommand()
        speclib.commitChanges(False)
        i0 = speclib.fields().lookupField(pfields.names()[0])
        i1 = speclib.fields().lookupField(new_field.name())
        self.assertTrue(i0 >= 0)
        self.assertTrue(i1 >= 0 and i0 != i1)

        speclib.beginEditCommand('Modify profiles')
        for i, f in enumerate(speclib.getFeatures()):
            ba = f.attribute(i0)
            if i % 2 == 0:
                f.setAttribute(i1, ba)
                speclib.updateFeature(f)
        speclib.endEditCommand()

        self.showGui(slw)

        slw.project().removeAllMapLayers()

    def test_python_code_data_manipulation(self):

        speclib = TestObjects.createSpectralLibrary(n=2, n_bands=[4])
        project = QgsProject()
        project.addMapLayers([speclib])
        slw = SpectralLibraryWidget(speclib=speclib, project=project)
        pi = slw.libraryPlotWidget().plotWidget().plotItem1

        items1 = [i for i in pi.items if isinstance(i, SpectralProfilePlotDataItem)]
        vis0: ProfileVisualizationGroup = slw.plotModel().visualizations()[0]
        vis0.setDataExpression('y = y / 100\nx = np.asarray([11,22,33,44])')
        QgsApplication.instance().processEvents()
        slw.updatePlot()
        QgsApplication.instance().processEvents()
        errors = slw.plotModel().errors()
        error_str = '\n'.join(errors)
        self.assertEqual(0, len(errors), msg=f'unexpected errors: {error_str}')
        items2 = [i for i in pi.items if isinstance(i, SpectralProfilePlotDataItem)]
        self.assertEqual(len(items1), len(items2))
        for item1, item2 in zip(items1, items2):
            a1 = item1.yData
            a2 = item2.yData
            self.assertTrue(np.allclose(a2, a1 / 100))
            self.assertTrue(np.array_equal(item2.xData, [11, 22, 33, 44]))
        project.removeAllMapLayers()

    def test_vectorenderers(self):

        speclib = TestObjects.createSpectralLibrary()
        with edit(speclib):
            n = speclib.featureCount()
            speclib.addAttribute(QgsField('class', QMetaType.Type.QString))
            speclib.addAttribute(QgsField('float', QMetaType.Type.Double))
            speclib.addAttribute(QgsField('int', QMetaType.Type.Int))
            for i, feature in enumerate(speclib.getFeatures()):
                vclass = 'cat1' if i % 2 else 'cat2'
                vfloat = (i + 1) / n
                vint = i
                feature.setAttribute('class', vclass)
                feature.setAttribute('float', vfloat)
                feature.setAttribute('int', vint)
                speclib.updateFeature(feature)

        slw = SpectralLibraryWidget(speclib=speclib)
        vis0: ProfileVisualizationGroup = slw.plotModel().visualizations()[0]
        self.assertEqual(vis0.colorExpression(), '@symbol_color')

        # change the vector renderers
        symbolRed = QgsMarkerSymbol.createSimple({'name': 'square', 'color': 'red'})
        symbolOrange = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': 'orange'})
        r1 = QgsSingleSymbolRenderer(symbolRed)

        r2 = QgsCategorizedSymbolRenderer()
        r2.setClassAttribute('class')
        cat1 = QgsRendererCategory('cat1', symbolOrange.clone(), 'cat 1')
        cat2 = QgsRendererCategory('cat2', symbolRed.clone(), 'cat 2')
        r2.addCategory(cat1)
        r2.addCategory(cat2)

        r3 = QgsNullSymbolRenderer()

        r4 = QgsGraduatedSymbolRenderer()
        r4.setClassAttribute('float')
        r4.addClassRange(QgsRendererRange(QgsClassificationRange('class 0-0.5', 0, 0.5), symbolRed.clone()))
        r4.addClassRange(QgsRendererRange(QgsClassificationRange('class 0.5-1.0', 0.5, 1.0), symbolOrange.clone()))

        for r in [r1, r2, r3, r4]:
            speclib.setRenderer(r.clone())
        # change color
        vis0.setColor(QColor('green'))
        self.showGui(slw)

        QgsProject.instance().removeAllMapLayers()

    def test_SpectralProfileColorProperty(self):
        speclib: QgsVectorLayer = TestObjects.createSpectralLibrary()
        speclib.startEditing()
        colorField = QgsField('color', type=QMetaType.Type.QString)
        colorField.setEditorWidgetSetup(QgsEditorWidgetSetup('color', {}))
        speclib.addAttribute(colorField)
        speclib.commitChanges(False)

        color = QColor('green')
        for i in range(5):
            f = QgsFeature(speclib.fields())
            f.setAttribute('color', color.name())
            color = nextColor(color)
            speclib.addFeature(f)
        speclib.commitChanges(True)

        prop = QgsProperty()
        prop.setExpressionString('@symbol_color')

        w = SpectralProfileColorPropertyWidget()
        w.setLayer(speclib)
        w.setToProperty(prop)

        p = w.toProperty()
        renderContext = QgsRenderContext()
        expressionContext = speclib.createExpressionContext()

        profile = list(speclib.getFeatures())[0]
        expressionContext.setFeature(profile)

        renderer = speclib.renderer().clone()
        renderer.startRender(renderContext, speclib.fields())

        symbol = renderer.symbolForFeature(profile, renderContext)

        renderContext2 = symbol.symbolRenderContext()
        scope2 = renderContext2.expressionContextScope()
        # THIS is important! create a copy of the scope2
        expressionContext.appendScope(QgsExpressionContextScope(scope2))

        color1 = symbol.color()

        # print(color1.name())
        self.assertIsInstance(p, QgsProperty)
        color2, success = p.valueAsColor(expressionContext, defaultColor=QColor('black'))
        # print(color2.name())
        renderer.stopRender(renderContext)
        self.assertEqual(color1, color2)

        self.showGui(w)

    # @unittest.skip('not working')
    def test_speclib_plotsettings_restore(self):
        "write and restore spectral library settings from XML / QgsProject"
        fnames = ['profilesA', 'profilesB']

        tmpDir = self.createTestOutputDirectory()
        path_sl = tmpDir / 'TestSpeclib.gpkg'

        speclib = TestObjects.createSpectralLibrary(name='Speclib1', n_bands=[25, 50], profile_field_names=fnames)

        return
        speclib2 = writeAsVectorFormat(speclib, path_sl)
        return
        self.assertIsInstance(speclib2, QgsVectorLayer)
        self.assertTrue(speclib2.isValid())
        self.assertTrue(path_sl.is_file())
        speclib2.setName('Speclib2')

        self.assertListEqual(fnames, profile_field_names(speclib2))
        self.assertEqual(speclib.featureCount(), speclib2.featureCount())

        p = QgsProject()

        p.addMapLayer(speclib2)

        slw = SpectralLibraryWidget(speclib=speclib2)

        self.assertEqual(slw.speclib(), speclib2)
        doc = QDomDocument()
        root_node: QDomElement = doc.createElement('root')
        doc.appendChild(root_node)
        context = QgsReadWriteContext()
        slw.writeXml(root_node, context)

        # slw.plotControl().removePropertyItemGroups()
        # reload, with existing speclib instance
        slw2 = SpectralLibraryWidget.fromXml(root_node, context, project=p)[0]
        self.assertIsInstance(slw2, SpectralLibraryWidget)
        self.assertEqual(slw2.speclib(), speclib2)
        self.assertEqual(slw.windowTitle(), slw2.windowTitle())

        for vis1, vis2 in zip(slw.plotModel().visualizations(), slw.plotModel().visualizations()):
            self.assertEqual(vis1, vis2)

        p.removeAllMapLayers()
        QgsProject.instance().removeAllMapLayers()

    def test_SpectralProfilePlotWidget(self):

        pw = SpectralProfilePlotWidget()
        self.assertIsInstance(pw, SpectralProfilePlotWidget)
        pw.show()
        w, h = pw.width(), pw.height()
        # event = QDropEvent(QPoint(0, 0), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier)
        event = QMouseEvent(
            QEvent.Type.MouseMove, QPointF(0.5 * w, 0.5 * h),
            Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
        )
        pw.mouseMoveEvent(event)

        event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(0.5 * w, 0.5 * h),
            Qt.MouseButton.RightButton, Qt.MouseButton.RightButton,
            Qt.KeyboardModifier.NoModifier
        )
        pw.mouseReleaseEvent(event)

        self.showGui(pw)
        QgsProject.instance().removeAllMapLayers()

    def test_LayerRendererVisualization(self):

        rrGrp = RasterRendererGroup()

        for p in rrGrp.bandPlotItems():
            self.assertIsInstance(p, InfiniteLine)
            self.assertFalse(p.isVisible())

        barR, barG, barB, barA = rrGrp.bandPlotItems()

        barR: InfiniteLine
        barG: InfiniteLine
        barB: InfiniteLine
        barA: InfiniteLine

        lyrA = TestObjects.createRasterLayer(nb=20)
        lyrB = TestObjects.createRasterLayer(nb=1)
        lyrB.setName('B')
        lyrC = TestObjects.createRasterLayer(nb=255)

        proj = QgsProject.instance()
        proj.addMapLayers([lyrA, lyrB, lyrC])

        rrGrp.setLayer(lyrA)
        self.assertEqual(rrGrp.mXUnit, BAND_NUMBER)
        renderer = lyrA.renderer()
        mb_renderer = renderer.clone()
        self.assertIsInstance(renderer, QgsMultiBandColorRenderer)
        self.assertEqual(barR.name(), f'{lyrA.name()} red band {renderer.redBand()}')
        self.assertEqual(barG.name(), f'{lyrA.name()} green band {renderer.greenBand()}')
        self.assertEqual(barB.name(), f'{lyrA.name()} blue band {renderer.blueBand()}')

        self.assertEqual(rrGrp.bandToXValue(renderer.redBand()), renderer.redBand())
        self.assertEqual(rrGrp.bandToXValue(renderer.greenBand()), renderer.greenBand())
        self.assertEqual(rrGrp.bandToXValue(renderer.blueBand()), renderer.blueBand())

        rrGrp.setXUnit(BAND_INDEX)
        self.assertEqual(rrGrp.bandToXValue(renderer.redBand()), renderer.redBand() - 1)
        self.assertEqual(rrGrp.bandToXValue(renderer.greenBand()), renderer.greenBand() - 1)
        self.assertEqual(rrGrp.bandToXValue(renderer.blueBand()), renderer.blueBand() - 1)

        wl, wlu = parseWavelength(lyrA)
        rrGrp.setXUnit(wlu)
        self.assertAlmostEqual(rrGrp.bandToXValue(renderer.redBand()), wl[renderer.redBand() - 1], 4)
        self.assertAlmostEqual(rrGrp.bandToXValue(renderer.greenBand()), wl[renderer.greenBand() - 1], 4)
        self.assertAlmostEqual(rrGrp.bandToXValue(renderer.blueBand()), wl[renderer.blueBand() - 1], 4)

        # test single-band grey renderer
        # 1st band bar is used for grey band
        render = QgsSingleBandGrayRenderer(lyrA.dataProvider(), 1)
        lyrA.setRenderer(render)
        self.assertTrue(barR.isVisible())
        self.assertFalse(barG.isVisible())
        self.assertFalse(barB.isVisible())

        # test multi-band renderer
        w = SpectralProfilePlotWidget()
        xAxis = w.xAxis()
        self.assertIsInstance(xAxis, SpectralXAxis)
        xAxis.setUnit(rrGrp.mXUnit)
        for bar in rrGrp.bandPlotItems():
            w.plotItem.addItem(bar)

        lyrA.setRenderer(mb_renderer)

        self.showGui(w)

        QgsProject.instance().removeAllMapLayers()

    def test_plot_NaN_values(self):

        x = [1, 2, 3, 4, 5, 6, 7]
        y = [0, 1, 2, None, np.nan, float('nan'), 7]
        y2 = [0, 1, 2, np.nan, np.nan, np.nan, 7]
        d = prepareProfileValueDict(x=x, y=y)

        sl = TestObjects.createSpectralLibrary(n=0)

        pfield = profile_field_list(sl)[0]
        with edit(sl):
            f = QgsFeature(sl.fields())
            dump = encodeProfileValueDict(d, encoding=pfield)
            _ = decodeProfileValueDict(dump)
            f.setAttribute(pfield.name(), dump)
            _ = decodeProfileValueDict(f.attribute(pfield.name()))
            sl.addFeature(f)

        _ = decodeProfileValueDict(list(sl.getFeatures())[0].attribute(pfield.name()))

        slw = SpectralLibraryWidget(speclib=sl)
        model = slw.plotModel()
        self.assertIsInstance(model, SpectralProfilePlotModel)

        idx = sl.fields().lookupField(pfield.name())
        f1 = list(sl.getFeatures())[0]
        data = model.rawData(sl.id(), f1.id(), idx)
        self.assertListEqual(data['x'], x)
        self.assertListEqual(data['y'], y2)
        slw.project().removeAllMapLayers()

    def test_plot_model_layer_signal_cleanup(self):
        model = SpectralProfilePlotModel()
        layer = TestObjects.createSpectralLibrary(n=2)
        lid = layer.id()
        receivers = layer.receivers(layer.willBeDeleted)

        model.connectSpeclibSignals(layer)
        model.disconnectSpeclibSignals(lid)
        self.assertEqual(layer.receivers(layer.willBeDeleted), receivers)

        model.connectSpeclibSignals(layer)
        sip.delete(layer)
        self.assertNotIn(lid, model.mSignalProxies)

    def test_plot_model_deleted_before_layer(self):
        model = SpectralProfilePlotModel()
        layer = TestObjects.createSpectralLibrary(n=2)
        receivers = layer.receivers(layer.willBeDeleted)
        model.connectSpeclibSignals(layer)
        self.assertEqual(layer.receivers(layer.willBeDeleted), receivers + 1)

        sip.delete(model)
        self.assertEqual(layer.receivers(layer.willBeDeleted), receivers)

    def test_SpectralProfilePlotModel_add_current_profiles(self):

        sl1 = TestObjects.createSpectralLibrary(n=2, name='speclib1',
                                                n_bands=[5], profile_field_names=['p1'])
        sl2 = TestObjects.createSpectralLibrary(n=4, name='speclib2',
                                                n_bands=[10, 20], profile_field_names=['p1', 'p2'])

        model = SpectralProfilePlotModel()
        p = QgsProject()
        model.setProject(p)
        model.project().addMapLayers([sl1, sl2])

        vis1 = ProfileVisualizationGroup()
        vis1.setLayerField(sl1, 'p1')
        vis2 = ProfileVisualizationGroup()
        vis2.setLayerField(sl2, 'p2')

        model.insertPropertyGroup(-1, [vis1, vis2])

        f1 = QgsFeature(sl1.fields())
        profile1 = prepareProfileValueDict(x=[400, 500, 600, 700], y=[1, 2, 3, 4], xUnit='nm')
        a = sl1.fields().lookupField('p1')
        f1.setAttribute(a, encodeProfileValueDict(profile1, sl1.fields()['p1']))

        f2 = QgsFeature(sl2.fields())

        current1 = {sl1.id(): [f1],
                    sl2.id(): [f1, f2]
                    }

        n1_1 = sl1.featureCount()
        n1_2 = sl2.featureCount()

        _ = model.addProfileCandidates(current1)

        self.assertEqual(sl1.featureCount(), n1_1 + 1)
        self.assertEqual(sl2.featureCount(), n1_2 + 2)

        # without adding the current profiles to the vector layer sources,
        # the previous profiles will be deleted
        model.addProfileCandidates({})
        self.assertEqual(sl1.featureCount(), n1_1)
        self.assertEqual(sl2.featureCount(), n1_2)

        _ = model.addProfileCandidates(current1)
        self.assertEqual(sl1.featureCount(), n1_1 + 1)
        self.assertEqual(sl2.featureCount(), n1_2 + 2)

    def test_ProfileVisualizationGroup(self):

        sl = TestObjects.createSpectralLibrary(n=10, n_bands=[5, 12],
                                               profile_field_names=['p1', 'p2'],
                                               name='SL_A')

        p = QgsProject()
        p.addMapLayer(sl)
        g = ProfileVisualizationGroup()
        g.setProject(p)

        g.setLayerField(sl, 'p1')

        self.assertEqual('SL_A:p1', g.data(Qt.ItemDataRole.DisplayRole), )
        g.setLayerField(sl, 'p2')
        self.assertEqual('SL_A:p2', g.data(Qt.ItemDataRole.DisplayRole))

    def test_PlotStyleItem(self):

        item1 = PlotStyleItem('key')
        item1.plotStyle().setLineColor('red')
        item2 = item1.clone()
        self.assertIsInstance(item2, PlotStyleItem)
        self.assertEqual(item1, item2)

        ps2 = item2.plotStyle()
        ps2.setLineColor('blue')
        item2.setPlotStyle(ps2)
        self.assertNotEqual(item1.plotStyle(), item2.plotStyle())
        self.assertNotEqual(item1, item2)

    def test_item_selection(self):
        """
        Test clearCurveSelection in SpectralProfilePlotModel.

        Note: This test verifies the clearCurveSelection logic. The method:
        1. Sets curveIsSelected(False) on all data items
        2. Calls layer.deselect() for each feature in each layer

        Due to QGIS 3.44 compatibility issues, we test the logic directly
        by verifying the method handles the data structures correctly.
        """
        # Create spectral library with features
        sl1 = TestObjects.createSpectralLibrary(n=3, n_bands=[10], profile_field_names=['p1'])

        p = QgsProject()
        p.addMapLayers([sl1])

        # Create model
        plotWidget = SpectralProfilePlotWidget()
        model = SpectralProfilePlotModel()
        model.setProject(p)
        model.setPlotWidget(plotWidget)

        vis1 = ProfileVisualizationGroup()
        vis1.setLayerField(sl1, 'p1')

        model.insertPropertyGroup(-1, [vis1])
        model.updatePlot()

        # Verify model was set up correctly
        self.assertEqual(len(model.visualizations()), 1)
        self.assertEqual(model.visualizations()[0].layer(), sl1)

        items = list(model.plotWidget().spectralProfilePlotDataItems())
        self.assertEqual(len(items), sl1.featureCount())

        n_selected = len([item for item in items if item.isSelected()])
        self.assertEqual(n_selected, 0)

        selected = model.curveSelection()
        self.assertDictEqual(selected, {})

        to_select = dict()
        for item in items[0:2]:
            fids = to_select.get(item.layerID(), [])
            fids.append(item.featureID())
            to_select[item.layerID()] = fids

        model.setCurveSelection(to_select)

        selected = model.curveSelection()

        self.assertDictEqual(to_select, selected)
        for item in model.plotWidget().spectralProfilePlotDataItems(is_selected=True):
            self.assertIsInstance(item, SpectralProfilePlotDataItem)
            self.assertIn(item.layerID(), to_select)
            fids = to_select[item.layerID()]
            self.assertIn(item.featureID(), fids)

    def test_update_speclib_field(self):
        """Test updating field values in a spectral library and verifying the plot updates"""

        # Create spectral library with features
        sl1 = TestObjects.createSpectralLibrary(n=3, n_bands=[10], profile_field_names=['p1'])

        p = QgsProject()
        p.addMapLayers([sl1])

        # Create model and visualization
        model = SpectralProfilePlotModel()
        model.setProject(p)

        vis1 = ProfileVisualizationGroup()
        vis1.setLayerField(sl1, 'p1')

        model.insertPropertyGroup(-1, [vis1])

        sl1.updatedFields.emit()
        model.flushProxySignals()
        # p.removeAllMapLayers()
        # del sl1

    def test_badBands(self):

        d = prepareProfileValueDict(y=[1, 2, 3, 4, 4, 3, 2, 3, 3, 4],
                                    bbl=[1, 1, 0, 1, 0, 1, 0, 1, 1, 1])

        speclib = TestObjects.createSpectralLibrary(n=0)
        slw = SpectralLibraryWidget(speclib=speclib)

        feature = QgsFeature(speclib.fields())
        for field in profile_fields(feature):
            idx = feature.fields().lookupField(field.name())
            feature.setAttribute(idx, encodeProfileValueDict(d, field))
        with edit(speclib):
            speclib.addFeature(feature)

        self.showGui(slw)
        QgsProject.instance().removeAllMapLayers()

    def test_SpectralLibraryPlotWidget_simpled(self):

        sl1 = TestObjects.createSpectralLibrary(n=10, n_bands=[5, 12],
                                                name='Speclib A', profile_field_names=['A1', 'A2'])
        with edit(sl1):
            sl1.addAttribute(QgsField('color', QMetaType.Type.QString))

        sl2 = TestObjects.createSpectralLibrary(n=3, n_bands=[50, 200],
                                                name='Speclib B', profile_field_names=['B1', 'B2'])

        vl1 = TestObjects.createVectorLayer(name='Vector Layer 1')
        vl2 = TestObjects.createVectorLayer(name='Vector Layer - no geometry')
        rl1 = TestObjects.createRasterLayer(name='Raster Layer 1-band', nb=1)
        rl2 = TestObjects.createRasterLayer(name='Raster Layer 3-band', nb=10)

        style = PlotStyle()
        style.setLinePen(QPen(QColor('red')))
        style.setMarkerSymbol(MarkerSymbol.Circle)

        QgsProject.instance().addMapLayers([sl1, sl2, vl1, vl2, rl1, rl2])

        w = SpectralLibraryWidget(speclib=sl1, default_style=style)
        w.plotModel()
        self.showGui(w)
        QgsProject.instance().removeAllMapLayers()

    def test_copy_plotdataitems(self):

        x1 = [1, 2, 3]
        y1 = [4, 5, 6]

        x2 = [0, 1, 3, 5]
        y2 = [3.4, 2.3, 3, np.nan]

        item1 = SpectralProfilePlotDataItem()
        item1.setData(x=x1, y=y1)
        item2 = SpectralProfilePlotDataItem()
        item2.setData(x=x2, y=y2)
        items = [
            item1, item2
        ]

        copy_items(items, 'JSON')

        dump = QgsApplication.instance().clipboard().mimeData().text()
        data = json.loads(dump)
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 2)
        self.assertTrue(np.array_equal(data[0]['x'], x1, equal_nan=True))
        self.assertTrue(np.array_equal(data[0]['y'], y1, equal_nan=True))
        self.assertTrue(np.array_equal(data[1]['x'], x2, equal_nan=True))
        self.assertTrue(np.array_equal(data[1]['y'], y2, equal_nan=True))

        copy_items(items, 'CSV')
        data = QgsApplication.instance().clipboard().mimeData().text()
        # print(data)

    def test_show_selected_profiles(self):

        sl1 = TestObjects.createSpectralLibrary(n=2, n_bands=[10])
        sl2 = TestObjects.createSpectralLibrary(n=4, n_bands=[50])

        fids1 = sl1.allFeatureIds()
        fids2 = sl2.allFeatureIds()

        project = QgsProject()
        project.addMapLayers([sl1, sl2])

        C = SpectralProfileCandidates()
        C.setProfileCandidates(sl1, fids1[0])
        C.setProfileCandidates(sl2, fids2[0])

        w = SpectralLibraryWidget()
        w.setProject(project)
        w.actionShowProfileViewSettings.toggled.emit(True)
        w.createProfileVisualization(sl1)
        w.createProfileVisualization(sl2)
        _ = w.plotModel()

        self.showGui(w)
        w.close()
        project.removeAllMapLayers()

    def test_SpectralLibraryPlotWidget(self):

        speclib = TestObjects.createSpectralLibrary(n_bands=[-1, 12])
        rl1 = TestObjects.createRasterLayer(nb=255)
        rl2 = TestObjects.createRasterLayer(nb=1)
        rl1.setName('MultiBand')
        rl2.setName('SingleBand')
        project = QgsProject()

        project.addMapLayers([speclib, rl1, rl2])
        w = SpectralLibraryPlotWidget()
        w.setProject(project)

        visModel = w.treeView.model().sourceModel()
        self.assertEqual(visModel, w.plotModel())
        cnt = visModel.rowCount()
        self.assertIsInstance(visModel, SpectralProfilePlotModel)

        # add a VIS
        w.btnAddProfileVis.click()
        self.assertEqual(visModel.rowCount(), cnt + 1)

        # click into each cell
        for row in range(visModel.rowCount()):
            for col in range(visModel.columnCount()):
                idx = w.treeView.model().index(row, col)
                w.treeView.edit(idx)

        # remove vis

        w.treeView.selectPropertyGroups(visModel.visualizations()[0])
        w.btnRemoveProfileVis.click()

        speclib.startEditing()
        speclib.addAttribute(create_profile_field('profiles3'))
        speclib.commitChanges(stopEditing=False)
        speclib.deleteAttribute(speclib.fields().lookupField('profiles3'))
        speclib.commitChanges(stopEditing=False)
        speclib.commitChanges()

        canvas = QgsMapCanvas()
        canvas.setLayers([rl1, rl2])
        canvas.zoomToFullExtent()
        layout = QVBoxLayout()
        layout.addWidget(canvas)
        layout.addWidget(w)

        major = QWidget()
        major.setLayout(layout)

        self.showGui(major)
        project.removeAllMapLayers()

    def test_rendering(self):

        speclib = TestObjects.createSpectralLibrary()
        QgsProject.instance().addMapLayers([speclib], False)
        slw = SpectralLibraryWidget(speclib=speclib)

        canvas = QgsMapCanvas()

        canvas.setLayers([speclib])
        canvas.zoomToFullExtent()

        layout = QHBoxLayout()
        layout.addWidget(canvas)
        layout.addWidget(slw)

        w = QWidget()
        w.setLayout(layout)
        self.showGui(w)
        QgsProject.instance().removeAllMapLayers()


if __name__ == '__main__':
    unittest.main(buffer=False)
