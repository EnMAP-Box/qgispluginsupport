# coding=utf-8
"""Resources test.

.. note:: This program is free software; you can redistribute it and/or modify
     it under the terms of the GNU General Public License as published by
     the Free Software Foundation; either version 2 of the License, or
     (at your option) any later version.

"""

__author__ = 'benjamin.jakimow@geo.hu-berlin.de'

import json
import unittest

from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QWidget, QHBoxLayout
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRectangle
from qgis.gui import QgsMapCanvas
from qgis.gui import QgsMapToolPan

from qps.crosshair.crosshair import CrosshairMapCanvasItem, CrosshairStyle, CrosshairWidget, CrosshairDialog
from qps.maptools import CursorLocationMapTool
from qps.testing import TestCase, TestObjects, start_app
from qps.utils import SpatialPoint

start_app()


class CrosshairTests(TestCase):

    def test_Crosshair(self):
        # add site-packages to sys.data_source as done by enmapboxplugin.py

        lyr = TestObjects.createVectorLayer()
        # lyr2 = TestObjects.createRasterLayer(ns=2000, nl=3000, nb=3)
        lyr2 = TestObjects.createRasterLayer()
        layers = [lyr, lyr2]
        QgsProject.instance().addMapLayers(layers)
        refCanvas = QgsMapCanvas()
        refCanvas.setLayers([lyr2])
        refCanvas.setDestinationCrs(lyr.crs())
        refCanvas.setExtent(refCanvas.fullExtent())
        item = CrosshairMapCanvasItem(refCanvas)

        self.assertIsInstance(item, CrosshairMapCanvasItem)
        item.setRasterGridLayer(lyr2)
        item.setPosition(SpatialPoint.fromMapCanvasCenter(refCanvas))
        item.setVisibility(True)
        style = CrosshairStyle()
        style.setColor(QColor('blue'))
        self.assertIsInstance(style, CrosshairStyle)

        style.setVisibility(True)
        style.setShowPixelBorder(True)
        item.setCrosshairStyle(style)

        self.showGui(refCanvas)
        QgsProject.instance().removeAllMapLayers()

    def test_noCRS(self):
        refCanvas = QgsMapCanvas()
        refCanvas.setExtent(QgsRectangle(-1, -1, 1, 1))
        style = CrosshairStyle()
        self.assertIsInstance(style, CrosshairStyle)
        item = CrosshairMapCanvasItem(refCanvas)
        self.assertIsInstance(item, CrosshairMapCanvasItem)
        item.setCrosshairStyle(style)
        item.setPosition(refCanvas.center())

        self.showGui(refCanvas)

    def test_CRS(self):
        refCanvas = QgsMapCanvas()
        refCanvas.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:32721'))
        style = CrosshairStyle()
        self.assertIsInstance(style, CrosshairStyle)
        item = CrosshairMapCanvasItem(refCanvas)
        self.assertIsInstance(item, CrosshairMapCanvasItem)
        item.setCrosshairStyle(style)
        item.setPosition(refCanvas.center())

        self.showGui(refCanvas)

    def test_crosshair_maplayer(self):
        canvas = QgsMapCanvas()
        mc = CrosshairMapCanvasItem(canvas)

        lyr = TestObjects.createRasterLayer()

        lyr2 = TestObjects.createRasterLayer()
        mc.setRasterGridLayer(lyr)
        self.assertEqual(mc.rasterGridLayer(), lyr)
        mc.setRasterGridLayer(lyr2)
        self.assertEqual(mc.rasterGridLayer(), lyr2)

        lyr.willBeDeleted.emit()
        lyr2.willBeDeleted.emit()
        self.assertTrue(mc.rasterGridLayer() is None)

    def test_serialize_style(self):
        style1 = CrosshairStyle()

        style1.setColor(QColor('green'))
        style1.setMargin(12)
        style1.setVisibility(False)
        style1.setDotSize(7)
        style1.setGap(3)

        d1 = style1.asMap()
        self.assertIsInstance(d1, dict)

        s1 = style1.asJson()
        self.assertIsInstance(s1, str)

        d2 = json.loads(s1)
        self.assertIsInstance(d2, dict)
        self.assertDictEqual(d1, d2)
        style2 = CrosshairStyle.fromMap(d2)

        self.assertEqual(style2, style1)

    def test_crosshair_dialog(self):
        canvas = QgsMapCanvas()
        canvas.mapSettings().setBackgroundColor(QColor('blue'))
        d = CrosshairDialog(mapCanvas=canvas)

        self.showGui(d)

    def test_crosshair_widget(self):
        lyr = TestObjects.createRasterLayer()
        project = QgsProject()
        project.addMapLayer(lyr)

        canvas = QgsMapCanvas()
        canvas.setLayers([lyr])
        canvas.setDestinationCrs(lyr.crs())
        canvas.zoomToFullExtent()

        mt0 = QgsMapToolPan(canvas)
        canvas.setMapTool(mt0)
        canvas_item = CrosshairMapCanvasItem(canvas)
        canvas_item.setRasterGridLayer(lyr)
        canvas_item.setVisibility(True)
        canvas_item.setPosition(SpatialPoint.fromPixelPosition(lyr, 2, 3))

        style = canvas_item.crosshairStyle()
        style.setColor(QColor('blue'))
        canvas_item.setCrosshairStyle(style)
        canvas.update()

        def onLocationChanged(crs, point):
            canvas_item.setPosition(point)
            pass

        mt = CursorLocationMapTool(canvas)
        mt.sigLocationRequest.connect(onLocationChanged)
        canvas.setMapTool(mt)

        cw = CrosshairWidget()
        cw.copyCanvas(canvas)
        cw.setCrosshairStyle(cw.crosshairStyle())

        def onStyleChanged(style: CrosshairStyle):
            canvas_item.setCrosshairStyle(style)

        cw.sigCrosshairStyleChanged.connect(onStyleChanged)
        layout = QHBoxLayout()
        layout.addWidget(canvas)
        layout.addWidget(cw)
        w = QWidget()
        w.setLayout(layout)

        self.showGui(w)


if __name__ == "__main__":
    unittest.main(buffer=False)
