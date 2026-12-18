"""Prueba de humo: cada página corre sin excepciones con los datos de data/processed."""
import pytest
from streamlit.testing.v1 import AppTest

PAGINAS = ["hipotesis", "datos_netflix", "datos_titulos", "datos_externas",
           "bloques", "similitud", "pasaporte", "prediccion"]


@pytest.mark.parametrize("pagina", PAGINAS)
def test_pagina(pagina):
    at = AppTest.from_file("../streamlit_app.py", default_timeout=120)
    at.switch_page(f"app_pages/{pagina}.py").run()
    assert not at.exception, at.exception


def test_mercado_y_otro_titulo():
    at = AppTest.from_file("../streamlit_app.py", default_timeout=120)
    at.switch_page("app_pages/bloques.py").run()
    at.segmented_control(key="vista").set_value("Mercado").run()
    assert not at.exception
    at.switch_page("app_pages/pasaporte.py").run()
    at.selectbox[0].set_value(at.selectbox[0].options[500]).run()
    assert not at.exception
