"""Cálculos em condições de referência compatíveis."""

import math
from dataclasses import dataclass


class ConversorUnidades:
    M3_BBL = 0.158987294928

    @classmethod
    def metros(cls, barris):
        return barris * cls.M3_BBL

    @classmethod
    def barris(cls, metros):
        return metros / cls.M3_BBL

    @classmethod
    def rgo(cls, gas_mil, oleo):
        return gas_mil * 1000 / cls.metros(oleo) if oleo > 0 else None


@dataclass
class CurvaDeclinio:
    """Declínio nominal anual constante, tempo em anos de 365 dias."""

    inicial: float
    taxa: float

    def vazao(self, anos):
        return self.inicial * math.exp(-self.taxa * anos)

    def acumulado(self, anos):
        if not self.taxa:
            return 365 * self.inicial * anos
        return 365 * self.inicial * (-math.expm1(-self.taxa * anos)) / self.taxa
