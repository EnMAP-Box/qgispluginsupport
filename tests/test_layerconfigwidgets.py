# coding=utf-8
"""Resources test.

.. note:: This program is free software; you can redistribute it and/or modify
     it under the terms of the GNU General Public License as published by
     the Free Software Foundation; either version 3 of the License, or
     (at your option) any later version.

"""

__author__ = 'benjamin.jakimow@geo.hu-berlin.de'

import unittest
from typing import Match

from osgeo import gdal
from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtWidgets import QHBoxLayout, QPushButton, QTableView, QVBoxLayout, QWidget
from qgis.core import QgsField, QgsProject, QgsRasterLayer
from qgis.gui import QgsMapCanvas, QgsMapLayerComboBox, QgsMapLayerConfigWidget, QgsMapLayerConfigWidgetFactory, \
    QgsRasterTransparencyWidget

from qps.layerconfigwidgets.gdalmetadata import RX_OGR_URI, GDALMetadataModelConfigWidget
from qps.layerconfigwidgets.rasterbands import RasterBandComboBox
from qps.testing import TestCase, TestObjects, start_app

start_app()
LAYER_WIDGET_REPS = 5


class LayerConfigWidgetsTests(TestCase):

    def canvasWithLayer(self, lyr) -> QgsMapCanvas:
        c = QgsMapCanvas()
        c.setLayers([lyr])
        c.setDestinationCrs(lyr.crs())
        c.setExtent(lyr.extent())
        return c

    def test_transparency(self):
        lyr = TestObjects.createRasterLayer()
        c = QgsMapCanvas()
        c.setLayers([lyr])

        w1 = QgsRasterTransparencyWidget(lyr, c)

        btnApply = QPushButton('Apply')
        btnSync = QPushButton('Sync')

        def onApply():
            _ = [n.min() for n in lyr.dataProvider().userNoDataValues(1)]
            w1.apply()
            _ = [n.min() for n in lyr.dataProvider().userNoDataValues(1)]

        def onSync():
            _ = [n.min() for n in lyr.dataProvider().userNoDataValues(1)]
            w1.apply()
            _ = [n.min() for n in lyr.dataProvider().userNoDataValues(1)]
            w1.syncToLayer()
            _ = [n.min() for n in lyr.dataProvider().userNoDataValues(1)]

        btnApply.clicked.connect(onApply)
        btnSync.clicked.connect(onSync)

        w = QWidget()
        vbLayout = QVBoxLayout()
        lh = QHBoxLayout()
        lh.addWidget(btnApply)
        lh.addWidget(btnSync)
        vbLayout.addLayout(lh)
        vbLayout.addWidget(w1)
        w.setLayout(vbLayout)
        self.showGui(w)

    def test_fields_and_forms(self):
        from qps.layerconfigwidgets.vectorlayerfields import \
            LayerFieldsConfigWidgetFactory, LayerAttributeFormConfigWidgetFactory, \
            LayerFieldsConfigWidget, LayerAttributeFormConfigWidget

        lyr = TestObjects.createVectorLayer()
        c = self.canvasWithLayer(lyr)
        fFields = LayerFieldsConfigWidgetFactory()
        fForms = LayerAttributeFormConfigWidgetFactory()

        wFields = fFields.createWidget(lyr, c)
        wForms = fForms.createWidget(lyr, c)

        self.assertIsInstance(wFields, QgsMapLayerConfigWidget)
        self.assertIsInstance(wForms, QgsMapLayerConfigWidget)

        self.assertIsInstance(wFields, LayerFieldsConfigWidget)
        self.assertIsInstance(wForms, LayerAttributeFormConfigWidget)
        self.showGui([wFields, wForms])

    def test_rasterbandselection2(self):
        from qps.layerconfigwidgets.rasterbands import RasterBandConfigWidget, RasterBandConfigWidgetFactory

        from qpstestdata import ndvi_ts
        ndvi_ts = self.createImageCopy(ndvi_ts)
        lyrR = QgsRasterLayer(ndvi_ts)
        self.assertTrue(lyrR.isValid())
        cR = self.canvasWithLayer(lyrR)

        f = RasterBandConfigWidgetFactory()
        self.assertIsInstance(f, QgsMapLayerConfigWidgetFactory)
        self.assertTrue(f.supportsLayer(lyrR))
        w = f.createWidget(lyrR, cR, dockWidget=False)
        self.assertIsInstance(w, RasterBandConfigWidget)

        w = f.createWidget(lyrR, None, False, None)
        self.assertIsInstance(w, RasterBandConfigWidget)

        self.showGui([cR, w])

    def test_rasterbandComboBox(self):
        lyr = TestObjects.createRasterLayer(nb=255)
        cb = RasterBandComboBox()
        cb.setLayer(lyr)

        self.showGui(cb)

    def test_rasterbandselection(self):
        from qps.layerconfigwidgets.rasterbands import RasterBandConfigWidget, RasterBandConfigWidgetFactory

        lyrR = TestObjects.createRasterLayer(nb=200)
        lyrV = TestObjects.createVectorLayer()
        canvas = self.canvasWithLayer(lyrR)

        f = RasterBandConfigWidgetFactory()
        self.assertIsInstance(f, QgsMapLayerConfigWidgetFactory)
        self.assertTrue(f.supportsLayer(lyrR))
        self.assertFalse(f.supportsLayer(lyrV))
        w = f.createWidget(lyrR, canvas, dockWidget=False)
        self.assertIsInstance(w, RasterBandConfigWidget)
        if hasattr(w, 'changed'):
            # available in QGIS 4.4.
            w.changed.connect(w.apply)

        bt = QPushButton('Apply')

        def onApply():
            w.apply()
            canvas.refresh()

        bt.clicked.connect(onApply)
        layout = QVBoxLayout()
        layout.addWidget(canvas)
        layout.addWidget(w)
        layout.addWidget(bt)

        widget = QWidget()
        widget.setLayout(layout)
        self.showGui(widget)

    def test_gdalmetadata(self):
        layer = TestObjects.createRasterLayer(nb=10)
        md = GDALMetadataModelConfigWidget()
        md.setLayer(layer)

        mv = md.metadataView
        dv = md.bandDualView

        for view in [mv, dv]:
            md.updateFilter(view, 'wave', True, False)
            md.updateFilter(view, 'wave', False, False)
            md.updateFilter(view, 'wave', True, True)
            md.updateFilter(view, 'wave', False, True)

        # filter by reges

        self.showGui(md)

    def test_empty_gdalmetadata(self):
        lyrR = TestObjects.createRasterLayer(nb=100, eType=gdal.GDT_Byte)
        lyrV = TestObjects.createVectorLayer()
        lyrE = QgsRasterLayer()

        QgsProject.instance().addMapLayers([lyrR, lyrV, lyrE])
        # from qps.layerconfigwidgets.gdalmetadata import GDALMetadataModelConfigWidget
        cb = QgsMapLayerComboBox()
        # c = QgsMapCanvas()
        md = GDALMetadataModelConfigWidget()
        cb.layerChanged.connect(md.setLayer)
        vbLayout = QVBoxLayout()
        vbLayout.addWidget(cb)
        vbLayout.addWidget(md)
        w = QWidget()
        w.setLayout(vbLayout)

        self.showGui(w)
        QgsProject.instance().removeAllMapLayers()

    def test_rx_ogr_uri(self):
        match = RX_OGR_URI.search('qps/testvectordata.kml|layername=landcover|layerid=3')
        self.assertIsInstance(match, Match)
        D = match.groupdict()
        self.assertEqual(D.get('path'), 'qps/testvectordata.kml')
        self.assertEqual(D.get('layername'), 'landcover')
        self.assertEqual(D.get('layerid'), '3')

    def test_vectorfieldmodels(self):
        lyr = TestObjects.createVectorLayer()
        v = QTableView()
        from qps.layerconfigwidgets.vectorlayerfields import LayerFieldsTableModel
        m = LayerFieldsTableModel()
        m.setLayer(lyr)
        v.setModel(m)

        self.assertTrue(lyr.startEditing())
        f = QgsField('newField', QMetaType.Type.QString, 'String')
        lyr.addAttribute(f)
        self.assertTrue(lyr.commitChanges())
        self.showGui(v)


if __name__ == "__main__":
    unittest.main(buffer=False)
