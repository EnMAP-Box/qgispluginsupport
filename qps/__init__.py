# -*- coding: utf-8 -*-
# noinspection PyPep8Naming
"""
***************************************************************************
    <qps>/__init__.py
    QPS (QGIS Plugin Support) package definition
    ---------------------
    Beginning            : 2019-01-11
    Copyright            : (C) 2020 by Benjamin Jakimow
    Email                : benjamin.jakimow@geo.hu-berlin.de
***************************************************************************
    This program is free software; you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation; either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this software. If not, see <https://www.gnu.org/licenses/>.
***************************************************************************
"""

import json
import os
import sys
import warnings
from pathlib import Path
from typing import List, Optional

from qgis.PyQt.QtCore import PYQT_VERSION_STR
from qgis.core import Qgis, QgsApplication, QgsProviderRegistry, QgsSettings
from qgis.gui import QgisInterface, QgsMapLayerConfigWidgetFactory

# Qt version used by PyQtGraph
os.environ.setdefault('PYQTGRAPH_QT_LIB', f'PyQt{PYQT_VERSION_STR[0]}')
# Qt version used by matplotlib
os.environ.setdefault('QT_API', f'PyQt{PYQT_VERSION_STR[0]}')
MIN_QGIS_VERSION = '4.2'
__version__ = '2.1'

DIR_QPS = Path(__file__).parent
DIR_REPO = DIR_QPS.parent
DIR_UI_FILES = DIR_QPS / 'ui'
DIR_ICONS = DIR_UI_FILES / 'icons'
QPS_RESOURCE_FILE = DIR_QPS / 'qpsresources_rc.py'

MAPLAYER_CONFIGWIDGET_FACTORIES: List[QgsMapLayerConfigWidgetFactory] = list()

if Qgis.version() < MIN_QGIS_VERSION:
    warnings.warn(f'Your QGIS ({Qgis.QGIS_VERSION}) is outdated. '
                  f'Please update to QGIS >= {MIN_QGIS_VERSION}', RuntimeWarning)

KEY_MAPLAYERCONFIGWIDGETFACTORIES = 'qps/QPS_MAPLAYER_CONFIGWIDGET_FACTORIES'


def debugLog(msg: str, prefix: str = 'DEBUG:'):
    """
    Prints message 'msg' to console only if environmental variable DEBUG is set
    :param prefix:
    :param msg: str
    """
    if str(os.environ.get('DEBUG', False)).lower() in ['1', 'true']:
        print(f'{prefix} {msg}', flush=True)


def registerMapLayerConfigWidgetFactory(
    factory: QgsMapLayerConfigWidgetFactory
) -> Optional[QgsMapLayerConfigWidgetFactory]:
    """
    Register a new tab in the map layer properties dialog.
    :param factory: QgsMapLayerConfigWidgetFactory
    :type factory:
    :return: QgsMapLayerConfigWidgetFactory or None, if a factory with similar name was registered before by this method
    """
    # global MAPLAYER_CONFIGWIDGET_FACTORIES
    if not (isinstance(factory, QgsMapLayerConfigWidgetFactory)):
        raise AssertionError
    title = factory.title()

    settings = QgsSettings()
    registered = settings.value(
        KEY_MAPLAYERCONFIGWIDGETFACTORIES,
        defaultValue='[]',
        section=QgsSettings.Section.Plugins
    )
    registered = json.loads(registered)
    if not isinstance(registered, list):
        registered = []
    from qgis.utils import iface
    if isinstance(iface, QgisInterface) and title not in registered:
        MAPLAYER_CONFIGWIDGET_FACTORIES.append(factory)
        iface.registerMapLayerConfigWidgetFactory(factory)
        registered.append(title)
        settings.setValue(
            KEY_MAPLAYERCONFIGWIDGETFACTORIES,
            json.dumps(registered),
            section=QgsSettings.Section.Plugins
        )
        return factory
    else:
        return None


def unregisterMapLayerConfigWidgetFactory(factory: QgsMapLayerConfigWidgetFactory):
    """
    Unregister a previously registered tab in the map layer properties dialog.
    :param factory:
    :type factory:
    :return:
    :rtype:
    """
    if not (isinstance(factory, QgsMapLayerConfigWidgetFactory)):
        raise AssertionError

    title: str = factory.title()
    while factory in MAPLAYER_CONFIGWIDGET_FACTORIES:
        MAPLAYER_CONFIGWIDGET_FACTORIES.remove(factory)

    settings = QgsSettings()
    registered = settings.value(
        KEY_MAPLAYERCONFIGWIDGETFACTORIES,
        defaultValue='[]',
        section=QgsSettings.Section.Plugins
    )
    registered = json.loads(registered)
    while title in registered:
        registered.remove(title)

    from qgis.utils import iface
    if isinstance(iface, QgisInterface):
        iface.unregisterMapLayerConfigWidgetFactory(factory)
        QgsApplication.instance().messageLog().logMessage(
            f'Unregistered QgsMapLayerConfigWidgetFactory {factory.title()}', level=Qgis.MessageLevel.Info
        )


def mapLayerConfigWidgetFactories() -> List[QgsMapLayerConfigWidgetFactory]:
    """
    Returns registered QgsMapLayerConfigWidgetFactories
    :return: list of QgsMapLayerConfigWidgetFactories
    :rtype:
    """
    # global MAPLAYER_CONFIGWIDGET_FACTORIES
    return MAPLAYER_CONFIGWIDGET_FACTORIES[:]


def registerEditorWidgets():
    """
    Call this function to register QgsEditorWidgetFactories to the QgsEditorWidgetRegistry
    It is required that a QgsApplication has been instantiated.
    """
    if not (isinstance(QgsApplication.instance(), QgsApplication)):
        raise AssertionError('QgsApplication has not been instantiated')
    from .classification.classificationscheme import classificationSchemeEditorWidgetFactory
    classificationSchemeEditorWidgetFactory(register=True)

    from .speclib.gui.spectralprofileeditor import spectralProfileEditorWidgetFactory
    spectralProfileEditorWidgetFactory(register=True)

    from .plotstyling.plotstyling import plotStyleEditorWidgetFactory
    plotStyleEditorWidgetFactory(register=True)


def unregisterEditorWidgets():
    """
    Convenience function to remove registered widgets/factories.
    (Not implemented yet)
    """
    pass


def registerExpressionFunctions():
    try:
        from .expressionfunctions import registerQgsExpressionFunctions
        registerQgsExpressionFunctions()
    except Exception as ex:
        print('Failed to call qps.expressionfunctions.registerQgsExpressionFunctions()', file=sys.stderr)
        print(ex, file=sys.stderr)


def registerSpectralProfileSamplingModes():
    warnings.warn(DeprecationWarning('is not required anymore'), stacklevel=2)


_ADDED_DATA_PROVIDERS = []


def registerDataProviders():
    from .speclib.core.spectrallibraryrasterdataprovider import registerDataProvider

    reg = QgsProviderRegistry.instance()
    p1 = reg.providerList()
    registerDataProvider()
    added = [p for p in reg.providerList() if p not in p1]
    global _ADDED_DATA_PROVIDERS
    _ADDED_DATA_PROVIDERS = added


def unregisterDataProviders():
    for p in _ADDED_DATA_PROVIDERS:
        reg = QgsProviderRegistry.instance()
        reg.removeProvider(p)


def unregisterExpressionFunctions():
    from .expressionfunctions import unregisterQgsExpressionFunctions as _unregisterQgsExpressionFunctions
    _unregisterQgsExpressionFunctions()


def registerMapLayerConfigWidgetFactories():
    from .layerconfigwidgets.gdalmetadata import GDALMetadataConfigWidgetFactory
    from .layerconfigwidgets.rasterbands import RasterBandConfigWidgetFactory
    registerMapLayerConfigWidgetFactory(GDALMetadataConfigWidgetFactory())
    registerMapLayerConfigWidgetFactory(RasterBandConfigWidgetFactory())


def unregisterMapLayerConfigWidgetFactories():
    for factory in MAPLAYER_CONFIGWIDGET_FACTORIES[:]:
        unregisterMapLayerConfigWidgetFactory(factory)


def initResources():
    from .testing import initResourceFile
    initResourceFile(QPS_RESOURCE_FILE)


def initAll():
    initResources()
    registerEditorWidgets()
    registerExpressionFunctions()
    registerMapLayerConfigWidgetFactories()
    registerDataProviders()


def unloadAll():
    unregisterEditorWidgets()
    unregisterExpressionFunctions()
    unregisterMapLayerConfigWidgetFactories()
    unregisterDataProviders()
