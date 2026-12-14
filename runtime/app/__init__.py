"""Agents-CKO application package.

Justificativa de pasta: a taxonomia atual coloca código operacional em scripts/
e pilotos em tests/. Uma aplicação integrada com API, domínio, persistência,
kernel e orquestração exige um pacote importável único. app/ concentra essa
implementação sem alterar policies/, templates/, normative/ nem a versão zero.
"""
__version__ = "0.2.0-candidate"
FORMAL_APPROVAL = False
PROMOTION_AUTHORIZED = False
PRODUCTION_AUTHORIZED = False
