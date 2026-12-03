# -*- coding: utf-8 -*-
"""
GKI Generator - QGIS Processing tool 2: "Update GKI from a ZIP of yearly data"

Install: Processing Toolbox > Python icon > "Add Script to Toolbox..." > choose this file.
In the tool, set "GKI Generator folder" to the folder downloaded from GitHub (the one with
configs/, referencia/, common/ and qgis/). QGIS remembers the value for the next runs.
"""
import os
import sys

from qgis.core import (QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException,
                       QgsProcessingParameterBoolean, QgsProcessingParameterEnum,
                       QgsProcessingParameterFile, QgsProcessingParameterFolderDestination,
                       QgsProcessingParameterNumber, QgsProcessingContext)
from qgis.PyQt.QtCore import QCoreApplication

INDEX_CHOICES = ["IGE (GEI - geology)", "IIG (GII - geological integration)", "IGF (GPI - geophysics)",
                 "IGQ (GCI - geochemistry)", "IRM (MRI - mineral resources)"]
INDEX_CODES = ["IGE", "IIG", "IGF", "IGQ", "IRM"]


def _tr(s):
    return QCoreApplication.translate("GKIGenerator", s)


def _engine(folder):
    q = os.path.join(folder, "qgis")
    if not os.path.exists(os.path.join(q, "gki_core_qgis.py")):
        raise QgsProcessingException(
            f"'{folder}' is not the GKI Generator folder (qgis/gki_core_qgis.py not found).")
    for p in (q, folder):
        if p not in sys.path:
            sys.path.insert(0, p)
    import importlib
    import gki_core_qgis
    return importlib.reload(gki_core_qgis)


def _load(context, paths):
    for name, p in paths:
        if p and os.path.exists(p):
            context.addLayerToLoadOnCompletion(p, QgsProcessingContext.LayerDetails(name, context.project(), name))


class UpdateGKIFromZip(QgsProcessingAlgorithm):
    def group(self):
        return _tr("GKI Generator")

    def groupId(self):
        return "gki_generator"

    def _folder_param(self):
        try:                                  # run from the repository: suggest its folder
            here = os.path.dirname(os.path.abspath(__file__))
            default = os.path.dirname(here) if os.path.basename(here) == "qgis" else None
        except NameError:                     # copied to the QGIS scripts folder
            default = None
        return QgsProcessingParameterFile("FOLDER", _tr("GKI Generator folder (contains configs/, referencia/, common/, qgis/)"),
                                          behavior=QgsProcessingParameterFile.Folder, defaultValue=default)

    def createInstance(self):
        return UpdateGKIFromZip()

    def name(self):
        return "update_gki_from_zip"

    def displayName(self):
        return _tr("2. Update GKI from a ZIP of yearly data")

    def shortHelpString(self):
        return _tr("Reads a ZIP (or folder) with one sub-folder per year (2026/, 2027/ ...) and, inside each year, "
                   "one sub-folder per domain (IGE/, IIG/, IRM/, IGQ/, IGF/AERO/, IGF/GRAV/, IGF/MT/, "
                   "IGF/SISMICA_2D/, IGF/SISMICA_3D/, IGF/HIPER/).\n\n"
                   "Years are chained from the fixed 2025 rasters (configs/anos_fixos.json). A domain without "
                   "data in a year is copied from the previous year. Year folders 2024 and 2025 inside the ZIP "
                   "are ignored. Also writes the comparison report and the HTML panel.")

    def initAlgorithm(self, config=None):
        self.addParameter(self._folder_param())
        self.addParameter(QgsProcessingParameterFile("ZIP", _tr("ZIP file with the yearly data"),
                                                     fileFilter="ZIP (*.zip)"))
        self.addParameter(QgsProcessingParameterNumber("UNTIL", _tr("Last year to generate (0 = last year in the ZIP)"),
                                                       QgsProcessingParameterNumber.Integer, 0, minValue=0))
        self.addParameter(QgsProcessingParameterBoolean("REPORT_ONLY",
                                                        _tr("Reuse years already calculated in the output folder"),
                                                        False))
        self.addParameter(QgsProcessingParameterFolderDestination(
            "OUTPUT", _tr("Output folder (empty = GKI_update next to the ZIP)"), optional=True,
            createByDefault=False))

    def processAlgorithm(self, parameters, context, feedback):
        folder = self.parameterAsFile(parameters, "FOLDER", context)
        _engine(folder)
        import importlib
        import update_from_zip_qgis as up
        up = importlib.reload(up)
        zp = self.parameterAsFile(parameters, "ZIP", context)
        out = self.parameterAsString(parameters, "OUTPUT", context)
        if not out or out.upper().startswith("TEMPORARY_OUTPUT"):
            out = None
        until = self.parameterAsInt(parameters, "UNTIL", context) or None
        res = up.update(zp, out, until, self.parameterAsBool(parameters, "REPORT_ONLY", context),
                        callback=feedback.pushInfo)
        return {"OUTPUT": res}
