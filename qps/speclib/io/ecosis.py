# -*- coding: utf-8 -*-
# noinspection PyPep8Naming
"""
***************************************************************************
    speclib/io/ecosis.py

    Input/Output of EcoSYS spectral library data
    ---------------------
    Beginning            : 2019-08-23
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
import csv
import json
import os
import re
from pathlib import Path
from typing import List, Union, Optional, Tuple

from qgis.PyQt.QtCore import QUrlQuery
from qgis.core import QgsFeature, QgsField, QgsFields, QgsGeometry, QgsProcessingFeedback, \
    QgsVectorLayer, QgsFileUtils

from ..core import create_profile_field, is_profile_field
from ..core.spectralprofile import encodeProfileValueDict, prepareProfileValueDict, ProfileEncoding, \
    SpectralProfileFileReader, SpectralProfileFileWriter, groupBySpectralProperties, decodeProfileValueDict
from ...unitmodel import UnitConverterFunctionModel


class EcoSISSpectralLibraryWriter(SpectralProfileFileWriter):
    def __init__(self, *args, **kwds):
        super().__init__(*args, **kwds)

    @classmethod
    def id(cls) -> str:
        return 'EcoSIS'

    @classmethod
    def filterString(cls) -> str:
        return 'EcoSIS text file (*.csv)'

    def writeFeatures(
        self, path: str,
        features: List[QgsFeature],
        field_names=None,
        feedback: Optional[QgsProcessingFeedback] = None
    ) -> List[Path]:
        if feedback is None:
            feedback = QgsProcessingFeedback()

        field = self.mField

        grouped = groupBySpectralProperties(features, field=field, fwhm=False, bbl=False, mode='features')
        files = []

        converterModel = UnitConverterFunctionModel.instance()

        for i, (k, feat) in enumerate(grouped.items()):
            p = QgsFileUtils.uniquePath(path)
            feedback.pushInfo(f'Write {len(feat)} profiles to {p}')

            f = feat[0]
            f: QgsFeature
            with open(p, 'w', newline='') as csvfile:
                has_geom = f.hasGeometry()
                k = json.loads(k)
                wl = k.get('x')
                wlu = k.get('xUnit')

                func = converterModel.convertFunction(wlu, 'nm')
                wl = [int(v) for v in func(wl)]

                FIELDNAMES = dict()
                fields = f.fields()
                for fld in fields:
                    if fld.name() != field and not is_profile_field(fld):
                        FIELDNAMES[fld.name()] = fields.indexOf(fld.name())

                fieldnames = list(FIELDNAMES.keys())
                if has_geom:
                    fieldnames.append('latitude_y')
                    fieldnames.append('longitude_x')

                for v in wl:
                    fieldnames.append(v)

                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                for f in feat:

                    data = decodeProfileValueDict(f.attribute(field))
                    row = dict()

                    # define metadata
                    for name, idx in FIELDNAMES.items():
                        row[name] = f.attribute(idx)

                    # define geometry data
                    if has_geom:
                        pt = f.geometry().asPoint()
                        row['latitude_y'] = pt.y()
                        row['longitude_x'] = pt.x()

                    # define profile data
                    y = data['y']

                    for x, y in zip(wl, y):
                        row[x] = y

                    writer.writerow(row)

            files.append(path)

        return files


class EcoSISSpectralLibraryReader(SpectralProfileFileReader):
    rxIsWLField = re.compile(r'^(\d+(\.\d+)?)[ _]?(nm|um|μm)?$')

    def __init__(self, *args, **kwds):
        super().__init__(*args, **kwds)

        self.path()

    @classmethod
    def id(cls) -> str:
        return 'EcoSIS'

    @classmethod
    def shortHelp(cls) -> str:
        info = 'Ecological Spectral Information System (<a href="https://ecosis.org/">https://ecosis.org/</a>)'
        return info

    @classmethod
    def canReadFile(cls, path: Union[str, Path]) -> bool:
        path = Path(path)
        return path.suffix == '.csv'

    def asFeatures(self) -> List[QgsFeature]:

        csv_lyr: QgsVectorLayer = self.loadCSVLayer()
        csv_fields: QgsFields = csv_lyr.fields()

        md_fields: List[QgsField] = []
        wl_fields: List[QgsField] = []
        wl_fields_wl: List[Tuple[float, str]] = []

        # 1. read fields from the right to get all fields with wavelength information
        for field in reversed(csv_fields):
            if not field.isNumeric():
                break
            match_wl_field = self.rxIsWLField.match(field.name())
            if not match_wl_field:
                break
            wl = float(match_wl_field.group(1))
            wl_fields_wl.append((wl, field.name()))
            wl_fields.append(field)

        # 2. read field from left, except the wavelength fields
        wl_unit_field = None
        for i, field in enumerate(csv_fields):
            field: QgsField
            if field in wl_fields:
                continue
            if re.match(r'^wavelength units?$', field.name(), re.I):
                wl_unit_field = field.name()
            md_fields.append(field)

        # 3. read wavelength information from wavelength column header names
        csv_xvalue_indices = []
        x_unit = None

        x_values: List[float] = []
        for i, (wl, wl_field_name) in enumerate(sorted(wl_fields_wl, key=lambda x: x[0])):
            if wl_unit_field is None and x_unit is None:
                match = re.match('.*(nm|um|μm)$', wl_field_name)
                if match:
                    x_unit = match.group(1)
            csv_xvalue_indices.append(csv_fields.lookupField(wl_field_name))
            x_values.append(wl)

        # default: nm
        if wl_unit_field is None and x_unit is None:
            x_unit = 'nm'

        # append field to contain profile information
        dstFields = QgsFields()
        for field in md_fields:
            dstFields.append(field)
        profileField = create_profile_field(self.KEY_Reflectance, encoding=ProfileEncoding.Json)
        dstFields.append(profileField)

        # a lookup for the CSV field index to destination field index
        csv2dst = {csv_fields.lookupField(f.name()): dstFields.lookupField(f.name()) for f in md_fields}

        profiles: List[QgsFeature] = []

        for i, f in enumerate(csv_lyr.getFeatures()):

            f: QgsFeature
            f2 = QgsFeature(dstFields)

            # y = [f.attribute(field.name()) for field in wlFields]
            y = [f.attribute(j) for j in csv_xvalue_indices]

            if any(y):
                if wl_unit_field:
                    x_unit = f.attribute(wl_unit_field)

                d = prepareProfileValueDict(x=x_values, y=y, xUnit=x_unit)
                dump = encodeProfileValueDict(d, encoding=ProfileEncoding.Json)
                f2.setAttribute(profileField.name(), dump)

            if f.hasGeometry():
                g = f.geometry()
                f2.setGeometry(QgsGeometry(g))

            for iSrc, iDst in csv2dst.items():
                f2.setAttribute(iDst, f.attribute(iSrc))
            profiles.append(f2)

        del csv_lyr
        return profiles

    def loadCSVLayer(self, **kwargs) -> QgsVectorLayer:
        cLat = cLon = None
        wktField = None

        wavelength_fields = []

        # use the first data row to determine the field types
        with open(self.path(), newline='') as csvfile:
            reader = csv.reader(csvfile)
            hdr_row = next(reader)

            # from right to left: identify wavelength fields
            for c in reversed(hdr_row):
                if self.rxIsWLField.match(c):
                    wavelength_fields.append(c)
                else:
                    break
            wavelength_fields.reverse()

            # from left to right: identify coordinate fields
            for c in hdr_row:
                if c in wavelength_fields:
                    break
                if re.match(r'^(lat|latitude|northing|y)$', c, re.I):
                    cLat = c
                if re.match(r'^(lon|longitude|easting|x)$', c, re.I):
                    cLon = c
                if re.match(r'^(wkt|wktfield)$', c, re.I):
                    wktField = c

        # see https://api.qgis.org/api/classQgsVectorLayer.html#details or
        # https://qgis.org/pyqgis/master/core/QgsVectorLayer.html#delimited-text-file-data-provider-delimitedtext
        # for details of the delimitedtext driver
        query = QUrlQuery()
        # query.addQueryItem('encoding', 'UTF-8')
        query.addQueryItem('detectTypes', 'yes')
        # query.addQueryItem('watchFile', 'no')
        # query.addQueryItem('type', 'csv')
        # query.addQueryItem('subsetIndex', 'no')
        # query.addQueryItem('useHeader', 'yes')
        query.addQueryItem('delimiter', kwargs.get('delimiter', ','))
        query.addQueryItem('quote', kwargs.get('quote', '"'))
        if wktField:
            query.addQueryItem('wktField', wktField)
        else:
            if 'xField' in kwargs and 'yField' in kwargs:
                query.addQueryItem('xField', kwargs['xField'])
                query.addQueryItem('yField', kwargs['yField'])
            elif cLat and cLon:
                query.addQueryItem('xField', cLon)
                query.addQueryItem('yField', cLat)
        query.addQueryItem('crs', kwargs.get('crs', 'EPSG:4326'))
        query.addQueryItem('geomType', kwargs.get('geomType', 'point'))

        for field in wavelength_fields:
            query.addQueryItem('field', f'{field}:double')

        path = self.path()
        if not path.is_absolute():
            # resolve relative path to current working directory
            path = Path(os.getcwd()) / path

        uri = f'{path.as_uri()}?{query.toString()}'
        lyr = QgsVectorLayer(uri, self.path().name, 'delimitedtext')
        if not (lyr.isValid()):
            raise AssertionError(f'Unable to open {uri}')
        return lyr
