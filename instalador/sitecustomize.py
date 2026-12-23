# Este Python é só do Jarvis: usa as bibliotecas que vieram junto e ignora as que a pessoa instalou no Python dela.
import site
import sys

_dela = site.getusersitepackages().lower()
sys.path[:] = [p for p in sys.path if not p.lower().startswith(_dela)]
site.ENABLE_USER_SITE = False
