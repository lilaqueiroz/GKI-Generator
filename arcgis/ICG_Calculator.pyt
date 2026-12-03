# -*- coding: utf-8 -*-
"""ArcGIS Pro Python toolbox of the GKI Generator.
Add it in ArcGIS Pro: Catalog > Toolboxes > Add Toolbox > ICG_Calculator.pyt
"""
import os
import sys
import arcpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "common"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class Toolbox(object):
    def __init__(self):
        self.label = "ICG Calculator (SGB)"
        self.alias = "icg"
        self.tools = [AtualizarZIP, GerarICG, ValidarICG, RelatorioICG]


class GerarICG(object):
    def __init__(self):
        self.label = "1. Gerar / atualizar ICG"
        self.description = "Gera o ICG e os indices complementares (IGE, IIG, IGF, IGQ, IRM) a partir de um arquivo de configuracao do ano. Ano base fixo: 2024."
        self.canRunInBackground = False

    def getParameterInfo(self):
        p0 = arcpy.Parameter(displayName="Configuracao do ano (.json)", name="config", datatype="DEFile",
                             parameterType="Required", direction="Input")
        p0.filter.list = ["json"]
        p1 = arcpy.Parameter(displayName="Indices (vazio = todos + ICG)", name="indices", datatype="GPString",
                             parameterType="Optional", direction="Input", multiValue=True)
        p1.filter.type = "ValueList"
        p1.filter.list = ["IGE", "IIG", "IGF", "IGQ", "IRM"]
        return [p0, p1]

    def execute(self, params, messages):
        import importlib, icg_core
        importlib.reload(icg_core)
        inds = params[1].valueAsText.split(";") if params[1].valueAsText else None
        icg_core.executar(params[0].valueAsText, inds, callback=arcpy.AddMessage)


class ValidarICG(object):
    def __init__(self):
        self.label = "2. Validar contra rasters de referencia"
        self.canRunInBackground = False

    def getParameterInfo(self):
        return [arcpy.Parameter(displayName="Pasta gerada", name="ger", datatype="DEFolder", parameterType="Required", direction="Input"),
                arcpy.Parameter(displayName="Pasta de referencia", name="ref", datatype="DEFolder", parameterType="Required", direction="Input"),
                arcpy.Parameter(displayName="Sufixo do ano (ex.: 24)", name="suf", datatype="GPString", parameterType="Required", direction="Input")]

    def execute(self, params, messages):
        import validar
        ger, ref, suf = [p.valueAsText for p in params]
        for l in validar.main(ger, ref, suf, suf, os.path.join(ger, f"validacao_{suf}.csv")):
            arcpy.AddMessage(str(l))


class RelatorioICG(object):
    def __init__(self):
        self.label = "3. Relatorio comparativo (planilha, texto, mapas)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        p = arcpy.Parameter(displayName="Config do relatorio (.json)", name="cfg", datatype="DEFile", parameterType="Required", direction="Input")
        p.filter.list = ["json"]
        return [p]

    def execute(self, params, messages):
        import relatorio
        relatorio.main(params[0].valueAsText)


class AtualizarZIP(object):
    def __init__(self):
        self.label = "0. Atualizar a partir de ZIP (automatico)"
        self.description = ("Le um ZIP com subpastas por ano (2026/, 2027/ ...) e, em cada ano, subpastas por dominio "
                            "(IGE, IIG, IRM, IGQ, IGF/AERO, IGF/GRAV, IGF/MT, IGF/SISMICA_2D, IGF/SISMICA_3D, IGF/HIPER). "
                            "Calcula todos os anos encadeados a partir de 2025 e gera planilha, texto, mapas e painel. "
                            "2024 e 2025 sao fixos e inalteraveis; dominio sem dado = igual ao ano anterior.")
        self.canRunInBackground = False

    def getParameterInfo(self):
        p0 = arcpy.Parameter(displayName="ZIP com os dados anuais", name="zip", datatype="DEFile",
                             parameterType="Required", direction="Input")
        p0.filter.list = ["zip"]
        p1 = arcpy.Parameter(displayName="Pasta de resultados", name="saida", datatype="DEFolder",
                             parameterType="Required", direction="Input")
        p2 = arcpy.Parameter(displayName="Ultimo ano a gerar (opcional)", name="ate", datatype="GPLong",
                             parameterType="Optional", direction="Input")
        return [p0, p1, p2]

    def execute(self, params, messages):
        import importlib, contextlib, io, atualizar_zip, icg_core, relatorio
        for m in (icg_core, relatorio, atualizar_zip):
            importlib.reload(m)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            atualizar_zip.atualizar(params[0].valueAsText, params[1].valueAsText,
                                    params[2].value if params[2].value else None, callback=arcpy.AddMessage)
        for l in buf.getvalue().splitlines():
            arcpy.AddMessage(l)
