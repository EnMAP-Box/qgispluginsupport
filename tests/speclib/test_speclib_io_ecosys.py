from pathlib import Path

from qgis._core import QgsFeature

from qgis.core import QgsProject
from qgis.core import QgsVectorLayer
from qps.speclib.core import is_spectral_feature, is_spectral_library
from qps.speclib.core.spectrallibrary import SpectralLibraryUtils
from qps.speclib.core.spectralprofile import decodeProfileValueDict
from qps.speclib.io.ecosis import EcoSISSpectralLibraryReader
from qps.speclib.processing.importspectralprofiles import ImportSpectralProfiles
from qps.testing import start_app, TestCase
from qps.utils import file_search
from qpstestdata import DIR_ECOSIS

# noinspection PyPep8Naming

start_app()


class TestSpeclibIO_EcoSIS(TestCase):

    def test_format(self):

        path = DIR_ECOSIS / 'minimum_example.csv'
        self.assertTrue(path.is_file())
        reader = EcoSISSpectralLibraryReader(path)
        features = reader.asFeatures()
        self.assertEqual(len(features), 2)
        for f in features:
            self.assertIsInstance(f, QgsFeature)
            fields = f.fields()
            self.assertFalse(f.geometry().isNull())
            self.assertListEqual(['reflectance', 'Name', 'Attribute1', 'x', 'y'], fields.names())
            self.assertTrue(is_spectral_feature(f))

        s = ""

    def test_reading_speed(self):
        path = DIR_ECOSIS / 'fresh-leaf-spectra-to-estimate-leaf-traits-for-california-ecosystems.csv'

        self.assertTrue(path.is_file())

        reader = EcoSISSpectralLibraryReader(path)
        _ = reader.asFeatures()

    def test_EcoSIS_Reader(self):
        ecosysFiles = list(file_search(DIR_ECOSIS, '*.csv', recursive=True))

        for file in ecosysFiles:

            with open(file, 'r') as f:
                data = f.read()
                n_lines = len(data.strip().split('\n'))

            reader = EcoSISSpectralLibraryReader(file)
            features = reader.asFeatures()
            self.assertEqual(len(features), n_lines - 1)
            for f in features:
                self.assertTrue(is_spectral_feature(f))

    def test_read_EcoSIS_processing_alg(self):

        ecosysFiles = file_search(DIR_ECOSIS, '*.csv', recursive=True)

        OUTPUT_DIR = self.createTestOutputDirectory()

        for file in ecosysFiles:
            alg = ImportSpectralProfiles()
            alg.initAlgorithm({})

            path_output = OUTPUT_DIR / f'{Path(file).stem}.gpkg'
            context, feedback = self.createProcessingContextFeedback()
            p = QgsProject()
            context.setProject(p)
            par = {alg.P_INPUT: file,
                   alg.P_INPUT_TYPE: 'EcoSIS',
                   alg.P_OUTPUT: path_output.as_posix()
                   }

            self.assertTrue(alg.prepareAlgorithm(par, context, feedback))
            results = alg.processAlgorithm(par, context, feedback)
            results = alg.postProcessAlgorithm(context, feedback)
            lyr = results.get(ImportSpectralProfiles.P_OUTPUT)
            self.assertIsInstance(lyr, QgsVectorLayer)

            ANY_VALUE = dict()

            for f in lyr.getFeatures():
                dump = f.attribute('reflectance')
                data = decodeProfileValueDict(dump)
                for k in ['x', 'y', 'xUnit']:
                    self.assertIn(k, data)

                for n in f.fields().names():
                    a = f.attribute(n)

                    if a and n not in ANY_VALUE:
                        ANY_VALUE[n] = a

            for n in lyr.fields().names():
                self.assertTrue(
                    n in ANY_VALUE,
                    msg=f'Unable to read any valid value from column {n}:\n{file}'
                )

    def test_read_EcoSIS(self):

        ecosysFiles = file_search(DIR_ECOSIS, '*.csv', recursive=True)
        context, feedback = self.createProcessingContextFeedback()

        for path in ecosysFiles:
            # print('Read {}...'.format(path))

            # profiles = EcoSISSpectralLibraryIO.importProfiles(path, feedback=feedback)
            self.assertTrue(EcoSISSpectralLibraryReader.canReadFile(path))
            profiles = EcoSISSpectralLibraryReader(path).asFeatures()

            self.assertIsInstance(profiles, list)
            self.assertTrue(len(profiles) > 0)
            for p in profiles:
                self.assertTrue(is_spectral_feature(p))

            # print('Read {} (generic IO)...'.format(path))

            context, feedback = self.createProcessingContextFeedback()

            sl = SpectralLibraryUtils.readFromSource(path)
            self.assertTrue(is_spectral_library(sl))
            self.assertTrue(sl.featureCount() > 0)
