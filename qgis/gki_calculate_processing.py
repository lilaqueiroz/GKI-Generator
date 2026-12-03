# -*- coding: utf-8 -*-
"""
GKI Generator - QGIS Processing tool 1: "Calculate GKI for one year"

Install: Processing Toolbox > Python icon > "Add Script to Toolbox..." > choose this file.
In the tool, set "GKI Generator folder" to the folder downloaded from GitHub (the one with
configs/, referencia/, common/ and qgis/). QGIS remembers the value for the next runs.
Outputs come with a .qml style of the same name, so QGIS opens them already styled.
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


class CalculateGKI(QgsProcessingAlgorithm):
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
        return CalculateGKI()

    def name(self):
        return "calculate_gki"

    def displayName(self):
        return _tr("1. Calculate GKI for one year")

    def shortHelpString(self):
        return _tr("Calculates the Geoscientific Knowledge Index (GKI/ICG) and its five components for one year, "
                   "from a JSON configuration (configs/icg_YYYY.json).\n\n"
                   "GKI = 2*GEI + 0.5*GII + GPI + GCI + MRI, every index rescaled 1-10 with the fixed 2024 "
                   "baseline thresholds, and no pixel below the previous year (no regression).\n\n"
                   "Years 2024 (baseline) and 2025 are fixed: do not recalculate them over the official rasters.")

    def initAlgorithm(self, config=None):
        self.addParameter(self._folder_param())
        self.addParameter(QgsProcessingParameterFile("CONFIG", _tr("Year configuration (JSON)"), extension="json"))
        self.addParameter(QgsProcessingParameterEnum("INDICES", _tr("Recalculate only these indices (empty = all)"),
                                                     options=INDEX_CHOICES, allowMultiple=True, optional=True))
        self.addParameter(QgsProcessingParameterFolderDestination(
            "OUTPUT", _tr("Output folder (empty = 'saida' from the configuration)"), optional=True,
            createByDefault=False))
        self.addParameter(QgsProcessingParameterBoolean("LOAD", _tr("Open the results in the project"), True))

    def processAlgorithm(self, parameters, context, feedback):
        folder = self.parameterAsFile(parameters, "FOLDER", context)
        eng = _engine(folder)
        cfg_path = self.parameterAsFile(parameters, "CONFIG", context)
        sel = self.parameterAsEnums(parameters, "INDICES", context)
        indices = [INDEX_CODES[i] for i in sel] or None
        cfg = eng.load_config(cfg_path)
        out = self.parameterAsString(parameters, "OUTPUT", context)
        if out and not out.upper().startswith("TEMPORARY_OUTPUT"):
            cfg["saida"] = out
        if int(cfg["ano"]) <= 2025 and cfg.get("nao_regressao", True) is not False and not out:
            feedback.pushWarning("2024 and 2025 are fixed years: write them to a different output folder "
                                 "if you are only checking the reproduction.")
        os.makedirs(cfg["saida"], exist_ok=True)
        log = eng.Log(os.path.join(cfg["saida"], f"log_icg_{cfg.get('sufixo', str(cfg['ano'])[-2:])}.txt"),
                      callback=feedback.pushInfo)
        calc = eng.GKICalculator(cfg, log)
        res = calc.calculate(indices)
        if self.parameterAsBool(parameters, "LOAD", context):
            suf = calc.suffix
            _load(context, [(f"{i} {calc.year}", res.get(i)) for i in INDEX_CODES] +
                  [(f"GKI {calc.year} classes", res.get("ICG_classes")), (f"GKI {calc.year}", res.get("ICG"))])
        return {"OUTPUT": cfg["saida"]}
